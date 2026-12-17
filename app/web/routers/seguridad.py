"""Módulo seguridad: usuarios (listar, crear, editar), roles y activar/desactivar."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from app.core.auditoria import fila_a_dict
from app.core import crud
from app.core.errores import mensaje_de
from app.database import obtener_db
from app.modulos.seguridad import servicio
from app.modulos.seguridad.esquemas import UsuarioActualizar, UsuarioCrear
from app.modulos.seguridad.modelos import UsuarioRol
from app.web import opciones
from app.web.formularios import validar
from app.web.plantillas import Paginacion, entero, redirigir, render
from app.web.sesion import UsuarioWeb, flash, formulario, requiere

router = APIRouter(include_in_schema=False)

CLAVE_BUSQUEDA = "buscar:/seguridad/usuarios"   # el término de búsqueda vive en la sesión, nunca en la URL


@router.get("/seguridad/usuarios")
def usuarios(request: Request, pagina: str | None = None,
             db: Session = Depends(obtener_db), usuario: UsuarioWeb = Depends(requiere("seguridad"))):
    buscar = request.session.get(CLAVE_BUSQUEDA)
    pag = Paginacion(entero(pagina, 1), 0)
    filas: list = []
    try:
        filas, total = servicio.listar_usuarios(db, usuario.ctx, buscar=buscar or None, limite=pag.por_pagina,
                                                desplazamiento=pag.desplazamiento)
        pag = Paginacion(pag.pagina, total)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
    return render(request, "seguridad/usuarios.html", {"filas": filas, "pag": pag, "buscar": buscar or ""})


@router.post("/seguridad/usuarios")
def buscar_usuarios(request: Request, form: FormData = Depends(formulario),
                    usuario: UsuarioWeb = Depends(requiere("seguridad"))):
    request.session[CLAVE_BUSQUEDA] = (form.get("buscar") or "").strip()[:100]
    return redirigir("/seguridad/usuarios")


@router.post("/seguridad/usuarios/limpiar")
def limpiar_busqueda(request: Request, form: FormData = Depends(formulario),
                     usuario: UsuarioWeb = Depends(requiere("seguridad"))):
    request.session[CLAVE_BUSQUEDA] = ""
    return redirigir("/seguridad/usuarios")


def _formulario(request: Request, db: Session, *, valores: dict, usuario_id: int | None, roles: list[int],
                status: int = 200):
    return render(request, "seguridad/usuario_form.html", {
        "valores": valores, "usuario_id": usuario_id, "roles": opciones.roles(db), "roles_marcados": roles,
    }, status_code=status)


def _datos(form: FormData, creando: bool) -> tuple[dict, list[int]]:
    campos = ("nombre_usuario", "nombre_completo", "correo", "contrasena") if creando else \
        ("nombre_completo", "correo", "contrasena")
    datos = {c: (form.get(c) or "").strip() for c in campos}
    datos = {c: v for c, v in datos.items() if v}   # contraseña vacía al editar = no cambiarla
    datos["activo"] = "activo" in form
    return datos, [r for r in (entero(x) for x in form.getlist("roles")) if r is not None]


@router.get("/seguridad/usuarios/nuevo")
def nuevo(request: Request, db: Session = Depends(obtener_db), usuario: UsuarioWeb = Depends(requiere("seguridad"))):
    return _formulario(request, db, valores={"activo": True}, usuario_id=None, roles=[])


@router.post("/seguridad/usuarios/nuevo")
def crear(request: Request, form: FormData = Depends(formulario), db: Session = Depends(obtener_db),
          usuario: UsuarioWeb = Depends(requiere("seguridad"))):
    datos, roles = _datos(form, creando=True)
    try:
        modelo = validar(UsuarioCrear, datos, usuario.ctx, accion="Crear usuario", modulo="seguridad",
                         tabla="usuarios", operacion="INSERT")
        nuevo_usuario = servicio.guardar_usuario(db, usuario.ctx, None, modelo, roles)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
        valores = {k: v for k, v in datos.items() if k != "contrasena"}   # nunca se devuelve la contraseña
        return _formulario(request, db, valores=valores, usuario_id=None, roles=roles, status=400)
    flash(request, f"Se creó el usuario {nuevo_usuario.nombre_usuario}.")
    return redirigir("/seguridad/usuarios")


@router.get("/seguridad/usuarios/{usuario_id}/editar")
def editar(request: Request, usuario_id: int, db: Session = Depends(obtener_db),
           usuario: UsuarioWeb = Depends(requiere("seguridad"))):
    try:
        objeto = crud.obtener(db, usuario.ctx, servicio.RECURSO_USUARIOS, usuario_id)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
        return redirigir("/seguridad/usuarios")
    valores = fila_a_dict(objeto)
    valores.pop("contrasena_hash", None)
    roles = [r.rol_id for r in db.query(UsuarioRol).filter(UsuarioRol.usuario_id == usuario_id)]
    return _formulario(request, db, valores=valores, usuario_id=usuario_id, roles=roles)


@router.post("/seguridad/usuarios/{usuario_id}/editar")
def actualizar(request: Request, usuario_id: int, form: FormData = Depends(formulario),
               db: Session = Depends(obtener_db), usuario: UsuarioWeb = Depends(requiere("seguridad"))):
    datos, roles = _datos(form, creando=False)
    try:
        modelo = validar(UsuarioActualizar, datos, usuario.ctx, accion=f"Actualizar usuario #{usuario_id}",
                         modulo="seguridad", tabla="usuarios", operacion="UPDATE", registro_id=usuario_id)
        editado = servicio.guardar_usuario(db, usuario.ctx, usuario_id, modelo, roles)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
        valores = {k: v for k, v in datos.items() if k != "contrasena"}
        valores["nombre_usuario"] = form.get("nombre_usuario_fijo", "")
        return _formulario(request, db, valores=valores, usuario_id=usuario_id, roles=roles, status=400)
    flash(request, f"Se actualizó el usuario {editado.nombre_usuario}.")
    return redirigir("/seguridad/usuarios")


@router.post("/seguridad/usuarios/{usuario_id}/estado")
def cambiar_estado(request: Request, usuario_id: int, form: FormData = Depends(formulario),
                   db: Session = Depends(obtener_db), usuario: UsuarioWeb = Depends(requiere("seguridad"))):
    activar = form.get("activo") == "1"
    try:
        objeto = servicio.cambiar_estado_usuario(db, usuario.ctx, usuario_id, activar)
        flash(request, f"Usuario {objeto.nombre_usuario} {'activado' if activar else 'desactivado'}.",
              "success" if activar else "warning")
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
    return redirigir("/seguridad/usuarios")