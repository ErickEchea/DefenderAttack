from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.auditoria import ContextoAuditoria, obtener_contexto
from app.core.crud import registrar_crud
from app.database import obtener_db
from app.modulos.ventas import servicio
from app.modulos.ventas.esquemas import (
    ClienteActualizar, ClienteCrear, ClienteSalida, FacturaCrear, FacturaSalida, PagoCrear, PagoSalida,
)

router = APIRouter(prefix="/ventas", tags=["Ventas"])

registrar_crud(router, ruta="/clientes", recurso=servicio.RECURSO_CLIENTES, esquema_crear=ClienteCrear,
               esquema_actualizar=ClienteActualizar, esquema_salida=ClienteSalida)


@router.post("/facturas", response_model=FacturaSalida, status_code=201,
             summary="Crear factura (descuenta stock en la misma transacción)")
def crear_factura(datos: FacturaCrear, db: Session = Depends(obtener_db),
                  ctx: ContextoAuditoria = Depends(obtener_contexto)):
    return servicio.crear_factura(db, ctx, datos)


@router.get("/facturas", response_model=list[FacturaSalida], summary="Listar facturas")
def listar_facturas(cliente_id: int | None = None, estado: str | None = None,
                    limite: int = Query(50, ge=1, le=500),
                    db: Session = Depends(obtener_db), ctx: ContextoAuditoria = Depends(obtener_contexto)):
    return servicio.listar_facturas(db, ctx, cliente_id=cliente_id, estado=estado, limite=limite)[0]


@router.get("/facturas/{factura_id}", response_model=FacturaSalida, summary="Obtener factura")
def obtener_factura(factura_id: int, db: Session = Depends(obtener_db),
                    ctx: ContextoAuditoria = Depends(obtener_contexto)):
    return servicio.obtener_factura(db, ctx, factura_id)


@router.post("/facturas/{factura_id}/anular", response_model=FacturaSalida,
             summary="Anular factura (devuelve el stock)")
def anular_factura(factura_id: int, db: Session = Depends(obtener_db),
                   ctx: ContextoAuditoria = Depends(obtener_contexto)):
    return servicio.anular_factura(db, ctx, factura_id)


@router.post("/facturas/{factura_id}/pagos", response_model=PagoSalida, status_code=201,
             summary="Registrar pago de una factura")
def registrar_pago(factura_id: int, datos: PagoCrear, db: Session = Depends(obtener_db),
                   ctx: ContextoAuditoria = Depends(obtener_contexto)):
    return servicio.registrar_pago(db, ctx, factura_id, datos)


@router.get("/pagos", response_model=list[PagoSalida], summary="Listar pagos")
def listar_pagos(factura_id: int | None = None, limite: int = Query(100, ge=1, le=1000),
                 db: Session = Depends(obtener_db), ctx: ContextoAuditoria = Depends(obtener_contexto)):
    return servicio.listar_pagos(db, ctx, factura_id=factura_id, limite=limite)
