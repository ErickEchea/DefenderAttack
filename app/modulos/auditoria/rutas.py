"""Consulta de las bitácoras por API. Consultar la auditoría también queda auditado."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.auditoria import ContextoAuditoria, obtener_contexto
from app.database import obtener_db
from app.modulos.auditoria import servicio
from app.modulos.auditoria.servicio import FiltrosAuditoria

router = APIRouter(prefix="/auditoria", tags=["Auditoría"])


@router.get("/movimientos", summary="Operaciones exitosas (log_movimientos)")
def listar_movimientos(usuario: str | None = None, modulo: str | None = None, operacion: str | None = None,
                       origen: str | None = Query(
                           None, description="APP o TRIGGER"),
                       desde: date | None = None, hasta: date | None = None,
                       limite: int = Query(20, ge=1, le=500), desplazamiento: int = Query(0, ge=0),
                       db: Session = Depends(obtener_db), ctx: ContextoAuditoria = Depends(obtener_contexto)):
    filtros = FiltrosAuditoria(usuario=usuario, modulo=modulo, operacion=operacion, origen=origen,
                               desde=desde, hasta=hasta)
    return servicio.listar_movimientos(db, ctx, filtros, limite=limite, desplazamiento=desplazamiento)[0]


@router.get("/errores", summary="Operaciones fallidas (log_errores)")
def listar_errores(usuario: str | None = None, modulo: str | None = None, operacion: str | None = None,
                   codigo_error: str | None = None, desde: date | None = None, hasta: date | None = None,
                   limite: int = Query(20, ge=1, le=500), desplazamiento: int = Query(0, ge=0),
                   db: Session = Depends(obtener_db), ctx: ContextoAuditoria = Depends(obtener_contexto)):
    filtros = FiltrosAuditoria(usuario=usuario, modulo=modulo, operacion=operacion, codigo_error=codigo_error,
                               desde=desde, hasta=hasta)
    return servicio.listar_errores(db, ctx, filtros, limite=limite, desplazamiento=desplazamiento)[0]


@router.get("/resumen", summary="Conteo de operaciones por usuario y por módulo")
def resumen(db: Session = Depends(obtener_db), ctx: ContextoAuditoria = Depends(obtener_contexto)):
    return servicio.resumen(db, ctx)
