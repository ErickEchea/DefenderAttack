from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.auditoria import ContextoAuditoria, obtener_contexto
from app.core.crud import registrar_crud
from app.database import obtener_db
from app.modulos.inventario import servicio
from app.modulos.inventario.esquemas import (
    AjusteCrear, BodegaActualizar, BodegaCrear, BodegaSalida, MovimientoSalida, StockSalida,
)

router = APIRouter(prefix="/inventario", tags=["Inventario"])

registrar_crud(router, ruta="/bodegas", recurso=servicio.RECURSO_BODEGAS, esquema_crear=BodegaCrear,
               esquema_actualizar=BodegaActualizar, esquema_salida=BodegaSalida)


@router.get("/stock", response_model=list[StockSalida], summary="Consultar existencias")
def listar_stock(producto_id: int | None = None, bodega_id: int | None = None,
                 db: Session = Depends(obtener_db), ctx: ContextoAuditoria = Depends(obtener_contexto)):
    return servicio.listar_stock(db, ctx, producto_id=producto_id, bodega_id=bodega_id)[0]


@router.post("/ajustes", response_model=MovimientoSalida, status_code=201, summary="Ajuste manual de stock")
def crear_ajuste(datos: AjusteCrear, db: Session = Depends(obtener_db),
                 ctx: ContextoAuditoria = Depends(obtener_contexto)):
    return servicio.ajustar_stock(db, ctx, datos)


@router.get("/movimientos", response_model=list[MovimientoSalida], summary="Kardex de movimientos")
def listar_movimientos(producto_id: int | None = None, bodega_id: int | None = None,
                       limite: int = Query(100, ge=1, le=1000),
                       db: Session = Depends(obtener_db), ctx: ContextoAuditoria = Depends(obtener_contexto)):
    return servicio.listar_movimientos(db, ctx, producto_id=producto_id, bodega_id=bodega_id, limite=limite)[0]
