from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.auditoria import ContextoAuditoria, obtener_contexto
from app.core.crud import registrar_crud
from app.core.csrf import HEADER_CSRF, asegurar_token_csrf, establecer_cookie_csrf
from app.core.esquemas import Mensaje
from app.database import obtener_db
from app.modulos.seguridad import servicio
from app.modulos.seguridad.esquemas import (
    LoginEntrada, LoginSalida, RolActualizar, RolCrear, RolSalida,
    UsuarioActualizar, UsuarioCrear, UsuarioSalida,
)

router = APIRouter(prefix="/seguridad", tags=["Seguridad"])

registrar_crud(router, ruta="/roles", recurso=servicio.RECURSO_ROLES, esquema_crear=RolCrear,
               esquema_actualizar=RolActualizar, esquema_salida=RolSalida)
registrar_crud(router, ruta="/usuarios", recurso=servicio.RECURSO_USUARIOS, esquema_crear=UsuarioCrear,
               esquema_actualizar=UsuarioActualizar, esquema_salida=UsuarioSalida,
               permitir_eliminar=False)  # los usuarios se desactivan, no se borran


@router.post("/usuarios/{usuario_id}/roles/{rol_id}", response_model=Mensaje, status_code=201,
             summary="Asignar un rol a un usuario")
def asignar_rol(usuario_id: int, rol_id: int, db: Session = Depends(obtener_db),
                ctx: ContextoAuditoria = Depends(obtener_contexto)):
    servicio.asignar_rol(db, ctx, usuario_id, rol_id)
    return Mensaje(mensaje="Rol asignado")


@router.delete("/usuarios/{usuario_id}/roles/{rol_id}", response_model=Mensaje, summary="Quitar un rol a un usuario")
def quitar_rol(usuario_id: int, rol_id: int, db: Session = Depends(obtener_db),
               ctx: ContextoAuditoria = Depends(obtener_contexto)):
    servicio.quitar_rol(db, ctx, usuario_id, rol_id)
    return Mensaje(mensaje="Rol retirado")


@router.get("/csrf-token", summary="Obtener token anti-CSRF para peticiones mutadoras desde el frontend")
def obtener_csrf_token(request: Request, response: Response):
    token = asegurar_token_csrf(request)
    establecer_cookie_csrf(response, token)
    return {"csrf_token": token, "header": HEADER_CSRF}


@router.post("/login", response_model=LoginSalida, summary="Iniciar sesión (devuelve un token Bearer)")
def login(datos: LoginEntrada, db: Session = Depends(obtener_db),
          ctx: ContextoAuditoria = Depends(obtener_contexto)):
    sesion, usuario, roles = servicio.iniciar_sesion(
        db, ctx, datos.nombre_usuario, datos.contrasena)
    return LoginSalida(token=sesion.token, expira_en=sesion.expira_en, usuario=usuario.nombre_usuario, roles=roles)


@router.post("/logout", response_model=Mensaje, summary="Cerrar la sesión del token enviado")
def logout(request: Request, db: Session = Depends(obtener_db),
           ctx: ContextoAuditoria = Depends(obtener_contexto)):
    cabecera = request.headers.get("authorization", "")
    token = cabecera[7:].strip() if cabecera.lower(
    ).startswith("bearer ") else None
    servicio.cerrar_sesion(db, ctx, token)
    return Mensaje(mensaje="Sesión cerrada")
