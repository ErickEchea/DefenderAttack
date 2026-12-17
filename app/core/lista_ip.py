"""Lista blanca de IP para rutas administrativas (Erick).

Restringe el acceso a los módulos administrativos (seguridad y auditoría, tanto en la
interfaz web como en la API REST) usando exclusivamente la IP real de la conexión TCP
(`request.client.host`). Nunca se confía en cabeceras falsificables como `X-Forwarded-For`.
"""
import ipaddress
import time

from fastapi import Request

from app.config import config
from app.core.auditoria import _ip_valida, construir_contexto, registrar_error
from app.core.csrf import es_ruta_api
from app.core.errores import IpNoAutorizada
from app.database import SesionLocal

PREFIJOS_ADMIN = (
    "/seguridad",
    "/auditoria",
    "/api/seguridad/usuarios",
    "/api/seguridad/roles",
    "/api/auditoria",
)

_OPERACION_POR_METODO = {"GET": "SELECT", "POST": "INSERT", "PUT": "UPDATE", "PATCH": "UPDATE", "DELETE": "DELETE"}


def _normalizar_ruta(ruta: str) -> str:
    partes = [p for p in ruta.split("/") if p]
    return "/" + "/".join(partes)


def es_ruta_administrativa(ruta: str) -> bool:
    """Indica si la ruta corresponde a un recurso administrativo protegido por IP."""
    normalizada = _normalizar_ruta(ruta)
    return any(normalizada == prefijo or normalizada.startswith(f"{prefijo}/") for prefijo in PREFIJOS_ADMIN)


def obtener_ip_real(request: Request) -> str | None:
    """Devuelve únicamente la IP real del socket (`request.client.host`).

    No consulta `X-Forwarded-For` ni `X-Real-IP`, ya que un atacante puede inyectar
    esas cabeceras libremente para evadir la lista blanca.
    """
    if not request.client or not request.client.host:
        return None
    return request.client.host.strip()


def ip_en_lista_blanca(ip_texto: str | None, permitidas: tuple[str, ...] | None = None) -> bool:
    """Valida si `ip_texto` pertenece a una IP o subred CIDR autorizada (fail-closed)."""
    if not ip_texto:
        return False
    try:
        ip = ipaddress.ip_address(ip_texto)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped

    lista = config.admin_ips_permitidas if permitidas is None else permitidas
    for entrada in lista:
        try:
            red = ipaddress.ip_network(entrada, strict=False)
        except ValueError:
            continue
        if ip.version == red.version and ip in red:
            return True
    return False


def verificar_ip_administrativa(request: Request) -> None:
    """Bloquea con `IpNoAutorizada` (403) cualquier IP fuera de la lista blanca en rutas admin."""
    if not es_ruta_administrativa(request.url.path):
        return
    ip_real = obtener_ip_real(request)
    if not ip_en_lista_blanca(ip_real):
        raise IpNoAutorizada(ip_real)


def auditar_ip_no_autorizada(request: Request, exc: IpNoAutorizada) -> int | None:
    """Registra en `auditoria.log_errores` el intento bloqueado con la IP real del socket."""
    ruta = request.url.path
    partes = [p for p in ruta.strip("/").split("/") if p]
    if partes and partes[0] == "api":
        partes = partes[1:]
    modulo = partes[0] if partes and partes[0] in ("seguridad", "auditoria") else "sistema"
    tabla = partes[1].split(".")[0] if len(partes) >= 2 else None
    operacion = _OPERACION_POR_METODO.get(request.method, "SELECT")
    inicio = getattr(request.state, "inicio", None)
    duracion = int((time.perf_counter() - inicio) * 1000) if inicio else None
    datos_entrada = {
        "ip_real": exc.ip,
        "x_forwarded_for": request.headers.get("x-forwarded-for"),
    }
    try:
        with SesionLocal() as db:
            if es_ruta_api(ruta):
                ctx = construir_contexto(request, db)
            else:
                token_sesion = request.session.get("token") if "session" in request.scope else ""
                ctx = construir_contexto(request, db, token=token_sesion or "", permitir_x_usuario=False)
        ctx.ip_origen = _ip_valida(exc.ip)
        return registrar_error(
            ctx,
            accion=f"Lista blanca IP administrativa en {request.method} {ruta}",
            modulo=modulo,
            tabla=tabla,
            operacion=operacion,
            exc=exc,
            datos_entrada=datos_entrada,
            duracion_ms=duracion,
        )
    except Exception as fallo:  # noqa: BLE001
        print(f"[AUDITORIA] No se pudo auditar rechazo de lista blanca IP: {fallo!r}")
        return None
