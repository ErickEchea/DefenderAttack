"""Sesión web, control de acceso por rol, CSRF y mensajes flash.

La cookie de sesión (firmada con SECRET_KEY, httpOnly) solo guarda el token de
seguridad.sesiones y el token CSRF. En cada request el token se valida contra la
base de datos, así un logout o un usuario desactivado cortan el acceso de inmediato.
"""
import secrets
from dataclasses import dataclass, field

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from app.core.auditoria import ContextoAuditoria, construir_contexto
from app.core.csrf import HEADER_CSRF, asegurar_token_csrf, validar_origen
from app.core.errores import AccesoDenegado, CsrfInvalido
from app.database import obtener_db
from app.modulos.seguridad.modelos import Usuario
from app.modulos.seguridad.servicio import roles_de_usuario

# Área de la aplicación -> roles que pueden entrar
PERMISOS: dict[str, set[str]] = {
    "seguridad": {"ADMINISTRADOR"},
    "catalogo": {"ADMINISTRADOR", "VENDEDOR", "COMPRAS", "AUDITOR"},   # consulta
    "catalogo_editar": {"ADMINISTRADOR"},
    "inventario": {"ADMINISTRADOR", "BODEGUERO"},
    "compras": {"ADMINISTRADOR", "BODEGUERO", "COMPRAS"},
    "ventas": {"ADMINISTRADOR", "VENDEDOR"},
    "auditoria": {"ADMINISTRADOR"},
}


class NoAutenticado(Exception):
    """No hay sesión web válida: se redirige al login."""


@dataclass
class UsuarioWeb:
    id: int
    nombre_usuario: str
    nombre_completo: str
    roles: list[str]
    ctx: ContextoAuditoria = field(repr=False)

    def puede(self, area: str) -> bool:
        return bool(set(self.roles) & PERMISOS.get(area, set()))

    @property
    def es_admin(self) -> bool:
        return "ADMINISTRADOR" in self.roles


def contexto_web(request: Request, db: Session) -> ContextoAuditoria:
    """Contexto de auditoría a partir de la cookie (sin aceptar el header X-Usuario)."""
    return construir_contexto(request, db, token=request.session.get("token") or "", permitir_x_usuario=False)


def usuario_actual(request: Request, db: Session = Depends(obtener_db)) -> UsuarioWeb:
    if not request.session.get("token"):
        raise NoAutenticado()
    ctx = contexto_web(request, db)
    if ctx.usuario_id is None:   # sesión cerrada, vencida o usuario desactivado
        request.session.clear()
        raise NoAutenticado()
    nombre_completo = db.scalar(select(Usuario.nombre_completo).where(Usuario.id == ctx.usuario_id))
    usuario = UsuarioWeb(ctx.usuario_id, ctx.usuario, nombre_completo, roles_de_usuario(db, ctx.usuario_id), ctx)
    request.state.usuario = usuario
    return usuario


def requiere(area: str):
    """Dependencia: exige que el rol del usuario tenga acceso al área; si no, 403 auditado."""
    def dependencia(usuario: UsuarioWeb = Depends(usuario_actual)) -> UsuarioWeb:
        if not usuario.puede(area):
            error = AccesoDenegado(area.split("_")[0])
            error.ctx = usuario.ctx
            raise error
        return usuario
    return dependencia


# --------------------------------------------------------------------------- CSRF
def token_csrf(request: Request) -> str:
    return asegurar_token_csrf(request)


async def formulario(request: Request) -> FormData:
    """Dependencia para los POST de la web: valida origen y token CSRF (campo o cabecera)."""
    if not validar_origen(request):
        raise CsrfInvalido()
    datos = await request.form()
    esperado = request.session.get("csrf")
    recibido = datos.get("csrf_token") or request.headers.get(HEADER_CSRF)
    if not esperado or not isinstance(recibido, str) or not secrets.compare_digest(recibido, esperado):
        raise CsrfInvalido()
    return datos


# --------------------------------------------------------------------------- mensajes flash
def flash(request: Request, mensaje: str, tipo: str = "success") -> None:
    request.session.setdefault("_flash", []).append([tipo, mensaje])
    request.session["_flash"] = request.session["_flash"]


def obtener_flashes(request: Request) -> list[list[str]]:
    return request.session.pop("_flash", [])
