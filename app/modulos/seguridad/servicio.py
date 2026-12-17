"""Lógica del módulo seguridad (la usan la API y la web). Todo pasa por auditar()."""
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.config import config
from app.core.auditoria import ContextoAuditoria, auditar, fila_a_dict
from app.core.crud import Recurso
from app.core.errores import ErrorNegocio, NoEncontrado
from app.modulos.seguridad.esquemas import UsuarioActualizar, UsuarioCrear
from app.modulos.seguridad.modelos import Rol, Sesion, Usuario, UsuarioRol


def hashear(contrasena: str) -> str:
    return bcrypt.hashpw(contrasena.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verificar(contrasena: str, hash_guardado: str) -> bool:
    try:
        return bcrypt.checkpw(contrasena.encode("utf-8"), hash_guardado.encode("utf-8"))
    except ValueError:
        return False


def preparar_usuario(datos: dict) -> dict:
    """La contraseña en claro nunca llega a la BD: se reemplaza por su hash bcrypt."""
    if datos.get("contrasena") is not None:
        datos["contrasena_hash"] = hashear(datos.pop("contrasena"))
    else:
        datos.pop("contrasena", None)
    return datos


RECURSO_ROLES = Recurso(Rol, "seguridad", "roles", "rol", "roles", ("nombre",))
RECURSO_USUARIOS = Recurso(Usuario, "seguridad", "usuarios", "usuario", "usuarios",
                           ("nombre_usuario", "nombre_completo", "correo"), preparar_usuario)


def roles_de_usuario(db: Session, usuario_id: int) -> list[str]:
    return list(db.scalars(
        select(Rol.nombre).join(UsuarioRol, UsuarioRol.rol_id == Rol.id)
        .where(UsuarioRol.usuario_id == usuario_id).order_by(Rol.nombre)
    ).all())


# --------------------------------------------------------------------------- login / logout
def iniciar_sesion(db: Session, ctx: ContextoAuditoria, nombre_usuario: str, contrasena: str):
    """Valida credenciales con bcrypt y abre una sesión. Devuelve (sesion, usuario, roles)."""
    with auditar(db, ctx, accion=f"Iniciar sesión como '{nombre_usuario}'", modulo="seguridad",
                 tabla="sesiones", operacion="LOGIN",
                 datos_entrada={"nombre_usuario": nombre_usuario, "contrasena": contrasena}) as op:
        op.usuario = (nombre_usuario or "anonimo")[:100]   # se audita el usuario que intenta entrar
        usuario = db.scalar(select(Usuario).where(Usuario.nombre_usuario == nombre_usuario))
        if usuario is None or not verificar(contrasena, usuario.contrasena_hash):
            raise ErrorNegocio("Usuario o contraseña incorrectos", 401, "CREDENCIALES_INVALIDAS")
        if not usuario.activo:
            raise ErrorNegocio("El usuario está desactivado. Consulte con el administrador.", 403, "USUARIO_INACTIVO")

        ahora = datetime.now(timezone.utc)
        sesion = Sesion(usuario_id=usuario.id, token=secrets.token_hex(32), ip_origen=ctx.ip_origen,
                        user_agent=ctx.user_agent, expira_en=ahora + timedelta(hours=config.sesion_horas))
        usuario.ultimo_acceso = ahora
        db.add(sesion)
        db.flush()
        roles = roles_de_usuario(db, usuario.id)

        op.usuario_id = usuario.id
        op.registro_id = sesion.id
        op.datos_nuevos = {"sesion_id": sesion.id, "usuario_id": usuario.id, "expira_en": sesion.expira_en,
                           "roles": roles}
        op.accion_realizada = f"Inició sesión el usuario {usuario.nombre_usuario}"
    return sesion, usuario, roles


def cerrar_sesion(db: Session, ctx: ContextoAuditoria, token: str | None) -> None:
    with auditar(db, ctx, accion="Cerrar sesión", modulo="seguridad", tabla="sesiones", operacion="LOGOUT") as op:
        sesion = db.scalar(select(Sesion).where(Sesion.token == token, Sesion.cerrada_en.is_(None))) if token else None
        if sesion is None:
            raise ErrorNegocio("No hay una sesión activa para cerrar", 401, "SESION_INVALIDA")
        sesion.cerrada_en = datetime.now(timezone.utc)
        op.registro_id = sesion.id
        op.datos_anteriores = {"cerrada_en": None}
        op.datos_nuevos = {"cerrada_en": sesion.cerrada_en}
        op.accion_realizada = f"Cerró sesión el usuario {ctx.usuario}"


# --------------------------------------------------------------------------- roles
def asignar_rol(db: Session, ctx: ContextoAuditoria, usuario_id: int, rol_id: int) -> None:
    with auditar(db, ctx, accion=f"Asignar rol #{rol_id} al usuario #{usuario_id}", modulo="seguridad",
                 tabla="usuario_rol", operacion="INSERT",
                 datos_entrada={"usuario_id": usuario_id, "rol_id": rol_id}) as op:
        db.add(UsuarioRol(usuario_id=usuario_id, rol_id=rol_id))
        db.flush()
        op.registro_id = f"{usuario_id}-{rol_id}"
        op.datos_nuevos = {"usuario_id": usuario_id, "rol_id": rol_id}
        op.accion_realizada = f"Asignó el rol #{rol_id} al usuario #{usuario_id}"


def quitar_rol(db: Session, ctx: ContextoAuditoria, usuario_id: int, rol_id: int) -> None:
    with auditar(db, ctx, accion=f"Quitar rol #{rol_id} al usuario #{usuario_id}", modulo="seguridad",
                 tabla="usuario_rol", operacion="DELETE", registro_id=f"{usuario_id}-{rol_id}") as op:
        relacion = db.get(UsuarioRol, (usuario_id, rol_id))
        if relacion is None:
            raise NoEncontrado("asignación usuario-rol", f"{usuario_id}-{rol_id}")
        op.datos_anteriores = {"usuario_id": usuario_id, "rol_id": rol_id}
        db.delete(relacion)
        op.accion_realizada = f"Quitó el rol #{rol_id} al usuario #{usuario_id}"


def _definir_roles(db: Session, usuario_id: int, rol_ids: list[int]) -> tuple[list[int], list[int]]:
    anteriores = sorted(db.scalars(select(UsuarioRol.rol_id).where(UsuarioRol.usuario_id == usuario_id)).all())
    nuevos = sorted(set(rol_ids))
    db.execute(delete(UsuarioRol).where(UsuarioRol.usuario_id == usuario_id, UsuarioRol.rol_id.not_in(nuevos)))
    for rol_id in set(nuevos) - set(anteriores):
        db.add(UsuarioRol(usuario_id=usuario_id, rol_id=rol_id))
    db.flush()
    return anteriores, nuevos


# --------------------------------------------------------------------------- usuarios (web)
def listar_usuarios(db: Session, ctx: ContextoAuditoria, *, buscar: str | None, limite: int,
                    desplazamiento: int) -> tuple[list[dict], int]:
    """Usuarios con sus roles, para el listado de la web."""
    with auditar(db, ctx, accion="Consultar usuarios", modulo="seguridad", tabla="usuarios", operacion="SELECT",
                 datos_entrada={"buscar": buscar, "limite": limite, "desplazamiento": desplazamiento}) as op:
        consulta = select(Usuario)
        if buscar:
            patron = f"%{buscar}%"
            consulta = consulta.where(or_(Usuario.nombre_usuario.ilike(patron), Usuario.nombre_completo.ilike(patron),
                                          Usuario.correo.ilike(patron)))
        total = db.scalar(select(func.count()).select_from(consulta.subquery()))
        usuarios = db.scalars(consulta.order_by(Usuario.id).limit(limite).offset(desplazamiento)).all()
        filas = [{**fila_a_dict(u), "roles": roles_de_usuario(db, u.id)} for u in usuarios]
        op.accion_realizada = f"Consultó {len(filas)} de {total} usuarios"
    return filas, total


def guardar_usuario(db: Session, ctx: ContextoAuditoria, usuario_id: int | None,
                    datos: UsuarioCrear | UsuarioActualizar, rol_ids: list[int]) -> Usuario:
    """Crea (usuario_id=None) o edita un usuario y sus roles en UNA sola transacción auditada."""
    creando = usuario_id is None
    accion = "Crear usuario" if creando else f"Actualizar usuario #{usuario_id}"
    with auditar(db, ctx, accion=accion, modulo="seguridad", tabla="usuarios",
                 operacion="INSERT" if creando else "UPDATE", registro_id=usuario_id,
                 datos_entrada={**datos.model_dump(), "roles": rol_ids}) as op:
        if creando:
            usuario = Usuario(**preparar_usuario(datos.model_dump()))
            db.add(usuario)
            db.flush()
            roles_antes = []
        else:
            usuario = db.get(Usuario, usuario_id)
            if usuario is None:
                raise NoEncontrado("usuario", usuario_id)
            op.datos_anteriores = fila_a_dict(usuario)
            for campo, valor in preparar_usuario(datos.model_dump(exclude_unset=True)).items():
                setattr(usuario, campo, valor)
            usuario.actualizado_en = datetime.now(timezone.utc)
            db.flush()
        if not creando and usuario.id == ctx.usuario_id and not usuario.activo:
            raise ErrorNegocio("No puede desactivar su propio usuario", 409, "OPERACION_NO_PERMITIDA")
        roles_antes, roles_despues = _definir_roles(db, usuario.id, rol_ids)
        db.refresh(usuario)
        op.registro_id = usuario.id
        if op.datos_anteriores is not None:
            op.datos_anteriores["roles"] = roles_antes
        op.datos_nuevos = {**fila_a_dict(usuario), "roles": roles_despues}
        op.accion_realizada = (f"{'Creó' if creando else 'Actualizó'} usuario {usuario.nombre_usuario} "
                               f"(roles: {', '.join(map(str, roles_despues)) or 'ninguno'})")
    return usuario


def cambiar_estado_usuario(db: Session, ctx: ContextoAuditoria, usuario_id: int, activo: bool) -> Usuario:
    verbo = "Activar" if activo else "Desactivar"
    with auditar(db, ctx, accion=f"{verbo} usuario #{usuario_id}", modulo="seguridad", tabla="usuarios",
                 operacion="UPDATE", registro_id=usuario_id, datos_entrada={"activo": activo}) as op:
        usuario = db.get(Usuario, usuario_id)
        if usuario is None:
            raise NoEncontrado("usuario", usuario_id)
        if usuario.id == ctx.usuario_id and not activo:
            raise ErrorNegocio("No puede desactivar su propio usuario", 409, "OPERACION_NO_PERMITIDA")
        op.datos_anteriores = {"activo": usuario.activo}
        usuario.activo = activo
        usuario.actualizado_en = datetime.now(timezone.utc)
        op.datos_nuevos = {"activo": usuario.activo}
        op.accion_realizada = f"{'Activó' if activo else 'Desactivó'} el usuario {usuario.nombre_usuario}"
    return usuario
