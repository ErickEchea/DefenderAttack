"""Aplicación web de TiendaSys (Jinja2 + Bootstrap 5) servida por el mismo FastAPI."""
import time
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.auditoria import registrar_error
from app.core.errores import AccesoDenegado, CsrfInvalido, analizar_excepcion
from app.database import SesionLocal
from app.web.plantillas import CARPETA, redirigir, render
from app.web.routers import auditoria, auth, catalogo, compras, dashboard, inventario, seguridad, ventas
from app.web.sesion import NoAutenticado, contexto_web, flash

MODULOS = ("seguridad", "catalogo", "inventario", "compras", "ventas", "auditoria")
OPERACION_POR_METODO = {"GET": "SELECT", "POST": "INSERT", "PUT": "UPDATE", "PATCH": "UPDATE", "DELETE": "DELETE"}
TITULOS = {400: "Solicitud inválida", 401: "No autenticado", 403: "Acceso denegado", 404: "Página no encontrada",
           405: "Método no permitido", 409: "Conflicto", 422: "Datos inválidos", 500: "Error del servidor"}


def es_api(request: Request) -> bool:
    ruta = request.url.path
    return ruta.startswith("/api") or ruta in ("/docs", "/redoc", "/openapi.json") or ruta.startswith("/docs/")


def _partes(ruta: str) -> list[str]:
    partes = [p for p in ruta.strip("/").split("/") if p]
    return partes[1:] if partes and partes[0] == "api" else partes


def modulo_de_ruta(ruta: str) -> str:
    partes = _partes(ruta)
    return partes[0] if partes and partes[0] in MODULOS else "sistema"


def tabla_de_ruta(ruta: str) -> str | None:
    """/ventas/clientes/nuevo -> clientes ; /auditoria/movimientos.csv -> log_movimientos"""
    partes = _partes(ruta)
    if len(partes) < 2 or partes[0] not in MODULOS:
        return None
    tabla = partes[1].split(".")[0]
    return {"movimientos": "log_movimientos" if partes[0] == "auditoria" else "movimientos_inventario",
            "errores": "log_errores", "ordenes": "ordenes_compra", "ajuste": "stock"}.get(tabla, tabla)


def operacion_de(request: Request) -> str:
    ruta = request.url.path
    if ruta.endswith("/login"):
        return "LOGIN"
    if ruta.endswith("/logout"):
        return "LOGOUT"
    return OPERACION_POR_METODO.get(request.method, "SELECT")


def pagina_error(request: Request, status: int, mensaje: str):
    return render(request, "error.html", {"status": status, "titulo": TITULOS.get(status, "Error"),
                                          "mensaje": mensaje}, status_code=status)


def _auditar_rechazo(request: Request, exc: Exception, ctx=None) -> None:
    """Registra en log_errores un rechazo ocurrido fuera de auditar() (403, CSRF, 422...)."""
    if ctx is None:
        with SesionLocal() as db:
            ctx = contexto_web(request, db)
    inicio = getattr(request.state, "inicio", None)
    registrar_error(ctx, accion=f"Acceder a {request.method} {request.url.path}", modulo=modulo_de_ruta(request.url.path),
                    tabla=tabla_de_ruta(request.url.path), operacion=operacion_de(request), exc=exc,
                    duracion_ms=int((time.perf_counter() - inicio) * 1000) if inicio else None)


def montar_web(app: FastAPI) -> None:
    app.mount("/static", StaticFiles(directory=str(CARPETA / "static")), name="static")
    for modulo in (auth, dashboard, seguridad, catalogo, inventario, compras, ventas, auditoria):
        app.include_router(modulo.router)

    @app.exception_handler(NoAutenticado)
    async def sin_sesion(request: Request, exc: NoAutenticado):
        flash(request, "Inicie sesión para continuar.", "info")
        return redirigir(f"/login?siguiente={quote(request.url.path)}")

    @app.exception_handler(AccesoDenegado)
    async def acceso_denegado(request: Request, exc: AccesoDenegado):
        _auditar_rechazo(request, exc, getattr(exc, "ctx", None))
        return pagina_error(request, 403, "Su rol no tiene permiso para entrar a esta sección. "
                                          "Si cree que es un error, consulte con el administrador.")

    @app.exception_handler(CsrfInvalido)
    async def csrf_invalido(request: Request, exc: CsrfInvalido):
        _auditar_rechazo(request, exc)
        return pagina_error(request, 403, exc.mensaje)

    @app.exception_handler(StarletteHTTPException)
    async def error_http(request: Request, exc: StarletteHTTPException):
        if es_api(request):
            return await http_exception_handler(request, exc)
        mensaje = exc.detail.get("mensaje") if isinstance(exc.detail, dict) else None
        if exc.status_code == 404 and not mensaje:
            mensaje = "La página que busca no existe."
        return pagina_error(request, exc.status_code, mensaje or "No se pudo completar la solicitud.")

    @app.exception_handler(RequestValidationError)
    async def error_validacion(request: Request, exc: RequestValidationError):
        """Datos rechazados antes de llegar al endpoint: también se registran en log_errores."""
        if es_api(request):
            with SesionLocal() as db:
                from app.core.auditoria import construir_contexto
                ctx = construir_contexto(request, db)
            inicio = getattr(request.state, "inicio", None)
            registrar_error(ctx, accion=f"Validación de datos en {request.method} {request.url.path}",
                            modulo=modulo_de_ruta(request.url.path),
                            tabla=tabla_de_ruta(request.url.path),
                            operacion=operacion_de(request), exc=exc, datos_entrada=exc.body,
                            duracion_ms=int((time.perf_counter() - inicio) * 1000) if inicio else None)
            return await request_validation_exception_handler(request, exc)
        _auditar_rechazo(request, exc)
        return pagina_error(request, 422, analizar_excepcion(exc).mensaje_usuario)

    @app.exception_handler(Exception)
    async def error_inesperado(request: Request, exc: Exception):
        try:
            _auditar_rechazo(request, exc)
        except Exception:  # noqa: BLE001 - la página de error debe mostrarse siempre
            pass
        if es_api(request):
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": {"mensaje": "Error interno del servidor", "codigo": "ERROR_INTERNO"}},
                                status_code=500)
        return pagina_error(request, 500, "Ocurrió un error inesperado. Intente de nuevo o contacte al administrador.")
