"""Módulo auditoría (solo administrador): movimientos, errores, detalle y exportación CSV."""
import csv
import io
import json
from datetime import date, datetime
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.errores import mensaje_de
from app.database import obtener_db
from app.modulos.auditoria import servicio
from app.modulos.auditoria.servicio import MODULOS, OPERACIONES, FiltrosAuditoria
from app.web.plantillas import Paginacion, entero, redirigir, render
from app.web.sesion import UsuarioWeb, flash, requiere

router = APIRouter(prefix="/auditoria", include_in_schema=False)

MAX_EXPORTACION = 50_000
VISTAS = {
    "movimientos": ("log_movimientos", servicio.listar_movimientos),
    "errores": ("log_errores", servicio.listar_errores),
}


def _fecha(valor: str | None) -> date | None:
    try:
        return date.fromisoformat(valor) if valor else None
    except ValueError:
        return None


def _filtros(request: Request) -> FiltrosAuditoria:
    q = request.query_params
    return FiltrosAuditoria(
        usuario=(q.get("usuario") or "").strip() or None,
        modulo=q.get("modulo") if q.get("modulo") in MODULOS else None,
        operacion=q.get("operacion") if q.get("operacion") in OPERACIONES else None,
        origen=q.get("origen") if q.get("origen") in ("APP", "TRIGGER") else None,
        codigo_error=(q.get("codigo_error") or "").strip() or None,
        desde=_fecha(q.get("desde")),
        hasta=_fecha(q.get("hasta")),
    )


def _vista(request: Request, db: Session, usuario: UsuarioWeb, vista: str):
    tabla, listar = VISTAS[vista]
    filtros = _filtros(request)
    pag = Paginacion(entero(request.query_params.get("pagina"), 1), 0, por_pagina=25)
    filas: list = []
    try:
        filas, total = listar(db, usuario.ctx, filtros, limite=pag.por_pagina, desplazamiento=pag.desplazamiento)
        pag = Paginacion(pag.pagina, total, por_pagina=25)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
    consulta = urlencode([(k, v) for k, v in request.query_params.multi_items() if k != "pagina" and v])
    return render(request, f"auditoria/{vista}.html", {
        "filas": filas, "pag": pag, "f": filtros, "modulos": MODULOS, "operaciones": OPERACIONES,
        "url_csv": f"/auditoria/{vista}.csv" + (f"?{consulta}" if consulta else ""),
    })


@router.get("/movimientos")
def movimientos(request: Request, db: Session = Depends(obtener_db),
                usuario: UsuarioWeb = Depends(requiere("auditoria"))):
    return _vista(request, db, usuario, "movimientos")


@router.get("/errores")
def errores(request: Request, db: Session = Depends(obtener_db), usuario: UsuarioWeb = Depends(requiere("auditoria"))):
    return _vista(request, db, usuario, "errores")


def _celda(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, (dict, list)):
        return json.dumps(valor, ensure_ascii=False, default=str)
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    return str(valor)


def _csv(request: Request, db: Session, usuario: UsuarioWeb, vista: str) -> Response:
    tabla, listar = VISTAS[vista]
    try:
        filas, _ = listar(db, usuario.ctx, _filtros(request), limite=MAX_EXPORTACION, exportar=True)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
        return redirigir(f"/auditoria/{vista}")
    salida = io.StringIO()
    escritor = csv.writer(salida, delimiter=";")
    if filas:
        escritor.writerow(filas[0].keys())
        for fila in filas:
            escritor.writerow([_celda(v) for v in fila.values()])
    nombre = f"{tabla}_{datetime.now():%Y%m%d_%H%M%S}.csv"
    return Response("﻿" + salida.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


@router.get("/movimientos.csv")
def exportar_movimientos(request: Request, db: Session = Depends(obtener_db),
                         usuario: UsuarioWeb = Depends(requiere("auditoria"))):
    return _csv(request, db, usuario, "movimientos")


@router.get("/errores.csv")
def exportar_errores(request: Request, db: Session = Depends(obtener_db),
                     usuario: UsuarioWeb = Depends(requiere("auditoria"))):
    return _csv(request, db, usuario, "errores")


@router.get("/{vista}/{registro_id}")
def detalle(request: Request, vista: str, registro_id: int, db: Session = Depends(obtener_db),
            usuario: UsuarioWeb = Depends(requiere("auditoria"))):
    if vista not in VISTAS:
        return redirigir("/auditoria/movimientos")
    tabla, _ = VISTAS[vista]
    try:
        registro = servicio.obtener_registro(db, usuario.ctx, tabla, registro_id)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
        return redirigir(f"/auditoria/{vista}")
    json_bonito = {k: json.dumps(registro[k], ensure_ascii=False, indent=2, default=str)
                   for k in ("datos_anteriores", "datos_nuevos", "datos_entrada") if registro.get(k) is not None}
    return render(request, "auditoria/detalle.html", {"r": registro, "vista": vista, "json": json_bonito})
