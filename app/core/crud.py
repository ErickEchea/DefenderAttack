"""CRUD genérico auditado.

- Funciones de servicio (listar / obtener / crear / actualizar / eliminar): cada una
  envuelve su trabajo en `auditar(...)`. Las usan tanto la API REST como la web.
- `registrar_crud`: genera los endpoints REST de un recurso a partir de esas funciones.
"""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.auditoria import ContextoAuditoria, auditar, fila_a_dict, obtener_contexto
from app.core.errores import NoEncontrado
from app.core.esquemas import EsquemaEntrada, Mensaje
from app.database import obtener_db


@dataclass(frozen=True)
class Recurso:
    """Describe una tabla que se administra con el CRUD genérico."""
    modelo: Any
    modulo: str
    tabla: str
    entidad: str
    entidad_plural: str
    campos_busqueda: tuple[str, ...] = ()
    preparar_datos: Callable[[dict], dict] | None = None

    def preparar(self, datos: dict) -> dict:
        return self.preparar_datos(datos) if self.preparar_datos else datos


class BusquedaEntrada(EsquemaEntrada):
    """Cuerpo de la búsqueda por API: el término viaja en el cuerpo del POST, nunca en la URL."""
    buscar: str | None = Field(None, max_length=100, description="Texto a buscar")
    limite: int = Field(50, ge=1, le=500)
    desplazamiento: int = Field(0, ge=0)


# --------------------------------------------------------------------------- servicios
def _buscar_o_404(db: Session, r: Recurso, id_: int):
    objeto = db.get(r.modelo, id_)
    if objeto is None:
        raise NoEncontrado(r.entidad, id_)
    return objeto


def listar(db: Session, ctx: ContextoAuditoria, r: Recurso, *, buscar: str | None = None,
           limite: int = 50, desplazamiento: int = 0) -> tuple[list, int]:
    """Devuelve (filas de la página, total de filas que cumplen el filtro)."""
    filtros = {"buscar": buscar, "limite": limite,
               "desplazamiento": desplazamiento}
    with auditar(db, ctx, accion=f"Consultar {r.entidad_plural}", modulo=r.modulo, tabla=r.tabla,
                 operacion="SELECT", datos_entrada=filtros) as op:
        consulta = select(r.modelo)
        if buscar and r.campos_busqueda:
            consulta = consulta.where(
                or_(*[getattr(r.modelo, c).ilike(f"%{buscar}%") for c in r.campos_busqueda]))
        total = db.scalar(
            select(func.count()).select_from(consulta.subquery()))
        filas = db.scalars(consulta.order_by(r.modelo.id).limit(
            limite).offset(desplazamiento)).all()
        op.accion_realizada = f"Consultó {len(filas)} de {total} {r.entidad_plural}" + (
            f" (filtro '{buscar}')" if buscar else "")
    return list(filas), total


def obtener(db: Session, ctx: ContextoAuditoria, r: Recurso, id_: int):
    with auditar(db, ctx, accion=f"Consultar {r.entidad} #{id_}", modulo=r.modulo, tabla=r.tabla,
                 operacion="SELECT", registro_id=id_) as op:
        objeto = _buscar_o_404(db, r, id_)
        op.accion_realizada = f"Consultó {r.entidad} #{id_}"
    return objeto


def crear(db: Session, ctx: ContextoAuditoria, r: Recurso, datos: BaseModel):
    with auditar(db, ctx, accion=f"Crear {r.entidad}", modulo=r.modulo, tabla=r.tabla,
                 operacion="INSERT", datos_entrada=datos) as op:
        objeto = r.modelo(**r.preparar(datos.model_dump()))
        db.add(objeto)
        db.flush()
        db.refresh(objeto)
        op.registro_id = objeto.id
        op.datos_nuevos = fila_a_dict(objeto)
        op.accion_realizada = f"Creó {r.entidad} #{objeto.id}"
    return objeto


def actualizar(db: Session, ctx: ContextoAuditoria, r: Recurso, id_: int, datos: BaseModel):
    with auditar(db, ctx, accion=f"Actualizar {r.entidad} #{id_}", modulo=r.modulo, tabla=r.tabla,
                 operacion="UPDATE", datos_entrada=datos, registro_id=id_) as op:
        objeto = _buscar_o_404(db, r, id_)
        op.datos_anteriores = fila_a_dict(objeto)
        cambios = r.preparar(datos.model_dump(exclude_unset=True))
        for campo, valor in cambios.items():
            setattr(objeto, campo, valor)
        if hasattr(r.modelo, "actualizado_en"):
            objeto.actualizado_en = datetime.now(timezone.utc)
        db.flush()
        db.refresh(objeto)
        op.datos_nuevos = fila_a_dict(objeto)
        op.accion_realizada = f"Actualizó {r.entidad} #{id_} (campos: {', '.join(cambios) or 'ninguno'})"
    return objeto


def eliminar(db: Session, ctx: ContextoAuditoria, r: Recurso, id_: int) -> None:
    with auditar(db, ctx, accion=f"Eliminar {r.entidad} #{id_}", modulo=r.modulo, tabla=r.tabla,
                 operacion="DELETE", registro_id=id_) as op:
        objeto = _buscar_o_404(db, r, id_)
        op.datos_anteriores = fila_a_dict(objeto)
        db.delete(objeto)
        db.flush()
        op.accion_realizada = f"Eliminó {r.entidad} #{id_}"


# --------------------------------------------------------------------------- endpoints REST
def registrar_crud(
    router: APIRouter,
    *,
    ruta: str,
    recurso: Recurso,
    esquema_crear: type[BaseModel],
    esquema_actualizar: type[BaseModel],
    esquema_salida: type[BaseModel],
    permitir_eliminar: bool = True,
) -> None:
    r = recurso

    @router.get(ruta, response_model=list[esquema_salida], summary=f"Listar {r.entidad_plural}")
    def listar_endpoint(
        limite: int = Query(50, ge=1, le=500),
        desplazamiento: int = Query(0, ge=0),
        db: Session = Depends(obtener_db),
        ctx: ContextoAuditoria = Depends(obtener_contexto),
    ):
        return listar(db, ctx, r, limite=limite, desplazamiento=desplazamiento)[0]

    # La búsqueda por texto va por POST: el término no debe quedar en la URL, el historial ni los logs.
    @router.post(f"{ruta}/buscar", response_model=list[esquema_salida],
                 summary=f"Buscar {r.entidad_plural}")
    def buscar_endpoint(
        filtros: BusquedaEntrada,
        db: Session = Depends(obtener_db),
        ctx: ContextoAuditoria = Depends(obtener_contexto),
    ):
        return listar(db, ctx, r, buscar=filtros.buscar, limite=filtros.limite,
                      desplazamiento=filtros.desplazamiento)[0]

    @router.get(f"{ruta}/{{id}}", response_model=esquema_salida, summary=f"Obtener {r.entidad}")
    def obtener_endpoint(id: int, db: Session = Depends(obtener_db),
                         ctx: ContextoAuditoria = Depends(obtener_contexto)):
        return obtener(db, ctx, r, id)

    @router.post(ruta, response_model=esquema_salida, status_code=201, summary=f"Crear {r.entidad}")
    def crear_endpoint(datos: esquema_crear, db: Session = Depends(obtener_db),
                       ctx: ContextoAuditoria = Depends(obtener_contexto)):
        return crear(db, ctx, r, datos)

    @router.put(f"{ruta}/{{id}}", response_model=esquema_salida, summary=f"Actualizar {r.entidad}")
    def actualizar_endpoint(id: int, datos: esquema_actualizar, db: Session = Depends(obtener_db),
                            ctx: ContextoAuditoria = Depends(obtener_contexto)):
        return actualizar(db, ctx, r, id, datos)

    # Métodos mínimos (CM-7): solo se expone DELETE en los recursos que lo necesitan
    if permitir_eliminar:
        @router.delete(f"{ruta}/{{id}}", response_model=Mensaje, summary=f"Eliminar {r.entidad}")
        def eliminar_endpoint(id: int, db: Session = Depends(obtener_db),
                              ctx: ContextoAuditoria = Depends(obtener_contexto)):
            eliminar(db, ctx, r, id)
            return Mensaje(mensaje=f"Se eliminó {r.entidad} #{id}")