from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.auditoria import ContextoAuditoria, obtener_contexto
from app.core.crud import registrar_crud
from app.database import obtener_db
from app.modulos.compras import servicio
from app.modulos.compras.esquemas import (
    OrdenCompraCrear, OrdenCompraSalida, ProveedorActualizar, ProveedorCrear, ProveedorSalida,
)

router = APIRouter(prefix="/compras", tags=["Compras"])

registrar_crud(router, ruta="/proveedores", recurso=servicio.RECURSO_PROVEEDORES, esquema_crear=ProveedorCrear,
               esquema_actualizar=ProveedorActualizar, esquema_salida=ProveedorSalida)


@router.post("/ordenes", response_model=OrdenCompraSalida, status_code=201, summary="Crear orden de compra")
def crear_orden(datos: OrdenCompraCrear, db: Session = Depends(obtener_db),
                ctx: ContextoAuditoria = Depends(obtener_contexto)):
    return servicio.crear_orden(db, ctx, datos)


@router.get("/ordenes", response_model=list[OrdenCompraSalida], summary="Listar órdenes de compra")
def listar_ordenes(estado: str | None = None, limite: int = Query(50, ge=1, le=500),
                   db: Session = Depends(obtener_db), ctx: ContextoAuditoria = Depends(obtener_contexto)):
    return servicio.listar_ordenes(db, ctx, estado=estado, limite=limite)[0]


@router.get("/ordenes/{orden_id}", response_model=OrdenCompraSalida, summary="Obtener orden de compra")
def obtener_orden(orden_id: int, db: Session = Depends(obtener_db),
                  ctx: ContextoAuditoria = Depends(obtener_contexto)):
    return servicio.obtener_orden(db, ctx, orden_id)


@router.post("/ordenes/{orden_id}/recibir", response_model=OrdenCompraSalida,
             summary="Recibir orden de compra (aumenta el stock)")
def recibir_orden(orden_id: int, db: Session = Depends(obtener_db),
                  ctx: ContextoAuditoria = Depends(obtener_contexto)):
    return servicio.recibir_orden(db, ctx, orden_id)


@router.post("/ordenes/{orden_id}/anular", response_model=OrdenCompraSalida, summary="Anular orden pendiente")
def anular_orden(orden_id: int, db: Session = Depends(obtener_db),
                 ctx: ContextoAuditoria = Depends(obtener_contexto)):
    return servicio.anular_orden(db, ctx, orden_id)
