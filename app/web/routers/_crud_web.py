"""Pantallas CRUD genéricas (listado con buscador y paginación, crear, editar, eliminar).

Cada acción llama a las funciones de app.core.crud, que ya envuelven todo en
auditar(): éxito -> log_movimientos, fallo -> rollback + log_errores.
"""
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from app.core import crud
from app.core.auditoria import fila_a_dict
from app.core.crud import Recurso
from app.core.errores import mensaje_de
from app.database import obtener_db
from app.web.formularios import Campo, leer_formulario, opciones_de, validar
from app.web.plantillas import Paginacion, entero, redirigir, render
from app.web.sesion import UsuarioWeb, flash, formulario, requiere


@dataclass
class Columna:
    titulo: str
    valor: Callable[[Any], Any]
    tipo: str = "texto"            # texto | dinero | bool | numero | codigo


@dataclass
class PantallaCrud:
    ruta: str
    titulo: str                    # plural, p. ej. "Productos"
    singular: str                  # p. ej. "producto"
    icono: str
    recurso: Recurso
    esquema_crear: type[BaseModel]
    esquema_actualizar: type[BaseModel]
    columnas: list[Columna]
    campos: list[Campo]
    area_ver: str
    area_editar: str
    femenino: bool = False
    extras: dict = field(default_factory=dict)

    @property
    def nuevo_texto(self) -> str:
        return f"{'Nueva' if self.femenino else 'Nuevo'} {self.singular}"


def registrar_crud_web(router: APIRouter, p: PantallaCrud) -> None:
    r = p.recurso
    clave_busqueda = f"buscar:{p.ruta}"

    def _formulario(request: Request, db: Session, *, valores: dict, objeto_id: int | None, status: int = 200):
        opciones = {c.nombre: opciones_de(c, db) for c in p.campos}
        return render(request, "crud/formulario.html", {
            "p": p, "valores": valores, "objeto_id": objeto_id, "opciones": opciones,
            "puede_editar": request.state.usuario.puede(p.area_editar),
        }, status_code=status)

    @router.get(p.ruta)
    def listar(request: Request, pagina: str | None = None,
               db: Session = Depends(obtener_db), usuario: UsuarioWeb = Depends(requiere(p.area_ver))):
        buscar = request.session.get(clave_busqueda)   # el término viaja por POST, nunca en la URL
        pag = Paginacion(entero(pagina, 1), 0)
        filas: list = []
        try:
            filas, total = crud.listar(db, usuario.ctx, r, buscar=buscar or None, limite=pag.por_pagina,
                                       desplazamiento=pag.desplazamiento)
            pag = Paginacion(pag.pagina, total)
        except HTTPException as exc:
            flash(request, mensaje_de(exc), "danger")
        return render(request, "crud/lista.html", {
            "p": p, "filas": filas, "pag": pag, "buscar": buscar or "",
            "puede_editar": usuario.puede(p.area_editar),
        })

    @router.post(p.ruta)
    def buscar_en_lista(request: Request, form: FormData = Depends(formulario),
                        usuario: UsuarioWeb = Depends(requiere(p.area_ver))):
        termino = (form.get("buscar") or "").strip()[:100]
        request.session[clave_busqueda] = termino
        return redirigir(p.ruta)

    @router.post(f"{p.ruta}/limpiar")
    def limpiar_busqueda(request: Request, form: FormData = Depends(formulario),
                         usuario: UsuarioWeb = Depends(requiere(p.area_ver))):
        request.session[clave_busqueda] = ""
        return redirigir(p.ruta)

    @router.get(f"{p.ruta}/nuevo")
    def nuevo(request: Request, db: Session = Depends(obtener_db),
              usuario: UsuarioWeb = Depends(requiere(p.area_editar))):
        valores = {c.nombre: True for c in p.campos if c.tipo == "checkbox"}
        return _formulario(request, db, valores=valores, objeto_id=None)

    @router.post(f"{p.ruta}/nuevo")
    def crear(request: Request, form: FormData = Depends(formulario), db: Session = Depends(obtener_db),
              usuario: UsuarioWeb = Depends(requiere(p.area_editar))):
        datos = leer_formulario(form, p.campos, creando=True)
        try:
            modelo = validar(p.esquema_crear, datos, usuario.ctx, accion=f"Crear {r.entidad}", modulo=r.modulo,
                             tabla=r.tabla, operacion="INSERT")
            objeto = crud.crear(db, usuario.ctx, r, modelo)
        except HTTPException as exc:
            flash(request, mensaje_de(exc), "danger")
            return _formulario(request, db, valores=dict(form), objeto_id=None, status=400)
        flash(request, f"Se creó {r.entidad} #{objeto.id} correctamente.")
        return redirigir(p.ruta)

    @router.get(f"{p.ruta}/{{objeto_id}}/editar")
    def editar(request: Request, objeto_id: int, db: Session = Depends(obtener_db),
               usuario: UsuarioWeb = Depends(requiere(p.area_ver))):
        try:
            objeto = crud.obtener(db, usuario.ctx, r, objeto_id)
        except HTTPException as exc:
            flash(request, mensaje_de(exc), "danger")
            return redirigir(p.ruta)
        return _formulario(request, db, valores=fila_a_dict(objeto), objeto_id=objeto_id)

    @router.post(f"{p.ruta}/{{objeto_id}}/editar")
    def actualizar(request: Request, objeto_id: int, form: FormData = Depends(formulario),
                   db: Session = Depends(obtener_db), usuario: UsuarioWeb = Depends(requiere(p.area_editar))):
        datos = leer_formulario(form, p.campos, creando=False)
        try:
            modelo = validar(p.esquema_actualizar, datos, usuario.ctx, accion=f"Actualizar {r.entidad} #{objeto_id}",
                             modulo=r.modulo, tabla=r.tabla, operacion="UPDATE", registro_id=objeto_id)
            crud.actualizar(db, usuario.ctx, r, objeto_id, modelo)
        except HTTPException as exc:
            flash(request, mensaje_de(exc), "danger")
            return _formulario(request, db, valores=dict(form), objeto_id=objeto_id, status=400)
        flash(request, f"Se actualizó {r.entidad} #{objeto_id} correctamente.")
        return redirigir(p.ruta)

    @router.post(f"{p.ruta}/{{objeto_id}}/eliminar")
    def eliminar(request: Request, objeto_id: int, form: FormData = Depends(formulario),
                 db: Session = Depends(obtener_db), usuario: UsuarioWeb = Depends(requiere(p.area_editar))):
        try:
            crud.eliminar(db, usuario.ctx, r, objeto_id)
            flash(request, f"Se eliminó {r.entidad} #{objeto_id}.")
        except HTTPException as exc:
            flash(request, mensaje_de(exc), "danger")
        return redirigir(p.ruta)