"""Protección anti-CSRF (Erick): validación de origen y token para API y web.

Capas de defensa:
1. Validación de cabeceras de origen (`Sec-Fetch-Site`, `Origin`, `Referer`) contra
   la lista blanca `CSRF_ORIGENES_CONFIABLES` en toda petición mutadora (POST/PUT/PATCH/DELETE).
2. Validación de token criptográfico (`secrets.compare_digest`) almacenado en la cookie
   de sesión firmada (`tiendasys_sesion`) y enviado por el frontend en el campo `csrf_token`
   de los formularios o en la cabecera `X-CSRF-Token` (leído desde `<meta name="csrf-token">`
   o la cookie auxiliar `tiendasys_csrf`).
"""
import secrets
import time
from urllib.parse import urlparse

from fastapi import Request, Response

from app.config import config
from app.core.auditoria import construir_contexto, registrar_error
from app.core.errores import CsrfInvalido
from app.database import SesionLocal

METODOS_SEGUROS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
COOKIE_SESION = "tiendasys_sesion"
COOKIE_CSRF = "tiendasys_csrf"
HEADER_CSRF = "X-CSRF-Token"

_MODULOS = ("seguridad", "catalogo", "inventario", "compras", "ventas", "auditoria")
_OPERACION_POR_METODO = {"GET": "SELECT", "POST": "INSERT", "PUT": "UPDATE", "PATCH": "UPDATE", "DELETE": "DELETE"}
_TIPOS_FORMULARIO = ("application/x-www-form-urlencoded", "multipart/form-data")


def es_ruta_api(ruta: str) -> bool:
    return ruta.startswith("/api") or ruta in ("/docs", "/redoc", "/openapi.json") or ruta.startswith("/docs/")


def extraer_origen(url: str | None) -> str | None:
    """Devuelve `scheme://netloc` en minúsculas si la URL es HTTP(S) válida; si no, None."""
    if not url:
        return None
    analizada = urlparse(url.strip())
    if analizada.scheme.lower() not in ("http", "https") or not analizada.netloc:
        return None
    return f"{analizada.scheme.lower()}://{analizada.netloc.lower()}"


def validar_origen(request: Request, origenes_confiables: tuple[str, ...] | None = None) -> bool:
    """Verifica `Sec-Fetch-Site`, `Origin` y `Referer` contra los orígenes confiables."""
    permitidos = set(config.csrf_origenes_confiables if origenes_confiables is None else origenes_confiables)

    fetch_site = (request.headers.get("sec-fetch-site") or "").strip().lower()
    if fetch_site == "cross-site":
        return False

    origin = request.headers.get("origin")
    if origin is not None:
        origen_normalizado = extraer_origen(origin)
        return origen_normalizado is not None and origen_normalizado in permitidos

    referer = request.headers.get("referer")
    if referer is not None:
        origen_referer = extraer_origen(referer)
        return origen_referer is not None and origen_referer in permitidos

    return True


def asegurar_token_csrf(request: Request) -> str:
    """Obtiene el token CSRF de la sesión firmada o genera uno nuevo de 256 bits."""
    if "csrf" not in request.session:
        request.session["csrf"] = secrets.token_urlsafe(32)
    return request.session["csrf"]


def token_csrf_valido(request: Request, recibido: str | None) -> bool:
    """Compara el token recibido contra el de la sesión en tiempo constante."""
    esperado = request.session.get("csrf")
    if not esperado or not isinstance(recibido, str) or not recibido:
        return False
    return secrets.compare_digest(recibido, esperado)


def es_peticion_de_navegador(request: Request) -> bool:
    """Detecta peticiones que portan cookies de sesión/CSRF o cabeceras de origen de navegador."""
    return (
        COOKIE_SESION in request.cookies
        or COOKIE_CSRF in request.cookies
        or "origin" in request.headers
        or "referer" in request.headers
        or "sec-fetch-site" in request.headers
    )


def validar_csrf_peticion(request: Request) -> None:
    """Aplica la política anti-CSRF para cualquier petición mutadora (POST, PUT, PATCH, DELETE)."""
    if request.method.upper() in METODOS_SEGUROS:
        return

    if not validar_origen(request):
        raise CsrfInvalido()

    header_token = request.headers.get(HEADER_CSRF)

    if es_ruta_api(request.url.path):
        # El login inicial sin cookies desde un cliente no autenticado aún no tiene sesión CSRF,
        # aunque sí queda protegido por la validación de Origin/Referer/Sec-Fetch-Site anterior.
        es_login_frio = (
            request.url.path == "/api/seguridad/login"
            and COOKIE_SESION not in request.cookies
            and COOKIE_CSRF not in request.cookies
            and header_token is None
        )
        if not es_login_frio and (es_peticion_de_navegador(request) or header_token is not None):
            if not token_csrf_valido(request, header_token):
                raise CsrfInvalido()
        return

    # Rutas web: los formularios HTML POST validan `csrf_token` en la dependencia `formulario()`.
    # Si llega una petición web mutadora que no es formulario HTML (p. ej. JSON o PUT/PATCH/DELETE),
    # se exige el token CSRF directamente en la cabecera X-CSRF-Token.
    tipo_contenido = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    es_formulario_post = request.method.upper() == "POST" and tipo_contenido in _TIPOS_FORMULARIO
    if not es_formulario_post and not token_csrf_valido(request, header_token):
        raise CsrfInvalido()


def establecer_cookie_csrf(respuesta: Response, token: str) -> None:
    """Expone el token en cookie legible por el frontend del mismo origen (SameSite=Lax)."""
    respuesta.set_cookie(
        COOKIE_CSRF,
        token,
        max_age=config.sesion_horas * 3600,
        httponly=False,
        samesite="lax",
        secure=config.usar_https,
        path="/",
    )


def sincronizar_cookie_csrf(request: Request, respuesta: Response) -> None:
    """Mantiene sincronizada la cookie `tiendasys_csrf` con el token de la sesión firmada."""
    if "session" not in request.scope:
        return
    token = request.session.get("csrf")
    if token and request.cookies.get(COOKIE_CSRF) != token:
        establecer_cookie_csrf(respuesta, token)


def auditar_csrf_invalido(request: Request, exc: CsrfInvalido) -> int | None:
    """Registra el intento CSRF rechazado en `auditoria.log_errores`."""
    ruta = request.url.path
    partes = [p for p in ruta.strip("/").split("/") if p]
    if partes and partes[0] == "api":
        partes = partes[1:]
    modulo = partes[0] if partes and partes[0] in _MODULOS else "sistema"
    tabla = partes[1].split(".")[0] if len(partes) >= 2 and partes[0] in _MODULOS else None
    operacion = "LOGIN" if ruta.endswith("/login") else ("LOGOUT" if ruta.endswith("/logout")
                                                         else _OPERACION_POR_METODO.get(request.method, "SELECT"))
    inicio = getattr(request.state, "inicio", None)
    duracion = int((time.perf_counter() - inicio) * 1000) if inicio else None
    datos_entrada = {
        "origin": request.headers.get("origin"),
        "referer": request.headers.get("referer"),
        "sec_fetch_site": request.headers.get("sec-fetch-site"),
        "header_csrf_enviado": HEADER_CSRF.lower() in request.headers,
    }
    try:
        with SesionLocal() as db:
            if es_ruta_api(ruta):
                ctx = construir_contexto(request, db)
            else:
                token_sesion = request.session.get("token") if "session" in request.scope else ""
                ctx = construir_contexto(request, db, token=token_sesion or "", permitir_x_usuario=False)
        return registrar_error(
            ctx,
            accion=f"Protección anti-CSRF en {request.method} {ruta}",
            modulo=modulo,
            tabla=tabla,
            operacion=operacion,
            exc=exc,
            datos_entrada=datos_entrada,
            duracion_ms=duracion,
        )
    except Exception as fallo:  # noqa: BLE001
        print(f"[AUDITORIA] No se pudo auditar rechazo CSRF: {fallo!r}")
        return None
