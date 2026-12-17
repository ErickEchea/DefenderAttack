"""TiendaSys - ventas e inventario con auditoría por esquemas.

Ejecutar:  uvicorn app.main:app --reload
Web:       http://127.0.0.1:8000/          (Jinja2 + Bootstrap, sesión con cookie firmada)
API REST:  http://127.0.0.1:8000/api/...   (Swagger en /docs)
"""
import secrets
import time
import uuid

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.middleware.sessions import SessionMiddleware

from app.config import config
from app.core.csrf import auditar_csrf_invalido, sincronizar_cookie_csrf, validar_csrf_peticion
from app.core.errores import CsrfInvalido, IpNoAutorizada
from app.core.lista_ip import auditar_ip_no_autorizada, verificar_ip_administrativa
from app.database import engine
from app.modulos.auditoria.rutas import router as auditoria_router
from app.modulos.catalogo.rutas import router as catalogo_router
from app.modulos.compras.rutas import router as compras_router
from app.modulos.inventario.rutas import router as inventario_router
from app.modulos.seguridad.rutas import router as seguridad_router
from app.modulos.ventas.rutas import router as ventas_router
from app.web import MODULOS, es_api, montar_web, pagina_error

app = FastAPI(
    title="TiendaSys",
    version="2.0.0",
    docs_url="/docs" if config.mostrar_docs else None,
    redoc_url="/redoc" if config.mostrar_docs else None,
    openapi_url="/openapi.json" if config.mostrar_docs else None,
    description=(
        "Sistema de ventas e inventario. La base de datos está fragmentada en esquemas "
        "(seguridad, catalogo, inventario, compras, ventas, auditoria) y cada operación "
        "queda registrada en `auditoria.log_movimientos` (éxito) o `auditoria.log_errores` (fallo).\n\n"
        "**API REST bajo `/api`.** La aplicación web está en `/`.\n\n"
        "**Identificación del usuario:** haga login en `/api/seguridad/login` y use el botón *Authorize* "
        "con el token, o para pruebas envíe el header `X-Usuario` (p. ej. `jperez`). "
        "La IP se toma de `X-Forwarded-For` o de la conexión."
    ),
)


def _politica_csp(nonce: str, ruta: str) -> str:
    """CSP estricta: todo se sirve desde el propio servidor; los <script> inline llevan nonce."""
    if ruta in ("/docs", "/redoc") or ruta.startswith("/docs/"):
        # Swagger UI / ReDoc de FastAPI cargan sus archivos desde cdn.jsdelivr.net con un script inline
        return ("default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https:; "
                "worker-src 'self' blob:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; "
                "object-src 'none'")
    return (f"default-src 'self'; script-src 'self' 'nonce-{nonce}'; style-src 'self'; "
            "img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; "
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


CABECERAS_SEGURIDAD = {
    # anti-clickjacking (navegadores antiguos)
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",            # anti MIME-sniffing
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}


# --- Anti-CSRF (Erick): valida origen y token CSRF en peticiones mutadoras (API y web)

@app.middleware("http")
async def proteccion_csrf(request: Request, call_next):
    try:
        validar_csrf_peticion(request)
    except CsrfInvalido as exc:
        id_error = auditar_csrf_invalido(request, exc)
        if es_api(request):
            return JSONResponse(
                {"detail": {"mensaje": exc.mensaje,
                            "codigo": exc.codigo, "id_error": id_error}},
                status_code=exc.status,
            )
        return pagina_error(request, exc.status, exc.mensaje)
    respuesta = await call_next(request)
    sincronizar_cookie_csrf(request, respuesta)
    return respuesta


# --- Lista blanca IP (Erick): restringe rutas administrativas usando request.client.host
@app.middleware("http")
async def lista_blanca_ip_admin(request: Request, call_next):
    try:
        verificar_ip_administrativa(request)
    except IpNoAutorizada as exc:
        id_error = auditar_ip_no_autorizada(request, exc)
        if es_api(request):
            return JSONResponse(
                {"detail": {"mensaje": exc.mensaje,
                            "codigo": exc.codigo, "id_error": id_error}},
                status_code=exc.status,
            )
        return pagina_error(request, exc.status, exc.mensaje)
    return await call_next(request)


@app.middleware("http")
async def asignar_id_solicitud(request: Request, call_next):
    """Cada request recibe un UUID que se guarda en la bitácora y se devuelve en X-Id-Solicitud.
    También se agregan las cabeceras de seguridad (CSP, X-Frame-Options, nosniff...) a toda respuesta."""
    request.state.id_solicitud = str(uuid.uuid4())
    request.state.inicio = time.perf_counter()
    request.state.csp_nonce = secrets.token_urlsafe(16)
    respuesta = await call_next(request)
    respuesta.headers["X-Id-Solicitud"] = request.state.id_solicitud
    respuesta.headers["Content-Security-Policy"] = _politica_csp(
        request.state.csp_nonce, request.url.path)
    respuesta.headers.update(CABECERAS_SEGURIDAD)
    # --- HSTS (Johao): obliga al navegador a usar solo HTTPS durante 1 año
    if request.url.scheme == "https":
        respuesta.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return respuesta


# Cookie de sesión firmada con SECRET_KEY (httpOnly, SameSite=Lax) para la aplicación web
app.add_middleware(
    SessionMiddleware,
    secret_key=config.secret_key,
    session_cookie="tiendasys_sesion",
    max_age=config.sesion_horas * 3600,
    same_site="lax",
    https_only=config.usar_https,
)

# --- CORS (Anthony): lista blanca de orígenes, compartida con Anti-CSRF (Erick)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(config.csrf_origenes_confiables),  # nunca "*"
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Authorization", "X-CSRF-Token"],
)

# ------------------------------------------------------------------ API REST (/api)
api = APIRouter(prefix="/api")
for router in (seguridad_router, catalogo_router, inventario_router, compras_router, ventas_router, auditoria_router):
    api.include_router(router)


@api.get("/", tags=["Sistema"], summary="Información del sistema")
def inicio():
    return {"sistema": "TiendaSys", "version": app.version,
            "documentacion": "/docs" if config.mostrar_docs else None,
            "web": "/", "modulos": MODULOS}


@api.get("/salud", tags=["Sistema"], summary="Verifica la conexión con PostgreSQL")
def salud():
    with engine.connect() as conexion:
        conexion.execute(text("SELECT 1"))
    return {"estado": "ok"}


app.include_router(api)

# ------------------------------------------------------------------ Aplicación web (/)
montar_web(app)
