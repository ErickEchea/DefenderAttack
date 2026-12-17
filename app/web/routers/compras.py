"""Módulo compras: proveedores y órdenes de compra (crear con varios ítems, recibir, anular)."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from app.core.errores import mensaje_de
from app.database import obtener_db
from app.modulos.compras import servicio
from app.modulos.compras.esquemas import OrdenCompraCrear, ProveedorActualizar, ProveedorCrear
from app.web import opciones
from app.web.formularios import Campo, consultar, validar
from app.web.plantillas import Paginacion, entero, redirigir, render
from app.web.routers._crud_web import Columna, PantallaCrud, registrar_crud_web
from app.web.sesion import UsuarioWeb, flash, formulario, requiere

router = APIRouter(include_in_schema=False)

registrar_crud_web(router, PantallaCrud(
    ruta="/compras/proveedores", titulo="Proveedores", singular="proveedor", icono="bi-truck",
    recurso=servicio.RECURSO_PROVEEDORES, esquema_crear=ProveedorCrear, esquema_actualizar=ProveedorActualizar,
    area_ver="compras", area_editar="compras",
    columnas=[
        Columna("RUC", lambda p: p.ruc, "codigo"),
        Columna("Razón social", lambda p: p.razon_social),
        Columna("Contacto", lambda p: p.contacto or ""),
        Columna("Teléfono", lambda p: p.telefono or ""),
        Columna("Correo", lambda p: p.correo or ""),
        Columna("Activo", lambda p: p.activo, "bool"),
    ],
    campos=[
        Campo("ruc", "RUC", requerido=True, solo_crear=True,
              attrs={"maxlength": 13, "minlength": 13, "pattern": "[0-9]{13}", "title": "13 dígitos"}, ancho=4),
        Campo("razon_social", "Razón social", requerido=True, attrs={"maxlength": 150}, ancho=8),
        Campo("contacto", "Persona de contacto", attrs={"maxlength": 100}, ancho=4),
        Campo("telefono", "Teléfono", attrs={"maxlength": 20}, ancho=4),
        Campo("correo", "Correo", "email", attrs={"maxlength": 150}, ancho=4),
        Campo("direccion", "Dirección", attrs={"maxlength": 255}, ancho=12),
        Campo("activo", "Activo", "checkbox", ancho=12),
    ],
))

ESTADOS = ("PENDIENTE", "RECIBIDA", "ANULADA")


@router.get("/compras/ordenes")
def ordenes(request: Request, estado: str | None = None, pagina: str | None = None,
            db: Session = Depends(obtener_db), usuario: UsuarioWeb = Depends(requiere("compras"))):
    pag = Paginacion(entero(pagina, 1), 0)
    filas: list = []
    try:
        filas, total = servicio.listar_ordenes(db, usuario.ctx, estado=estado if estado in ESTADOS else None,
                                               limite=pag.por_pagina, desplazamiento=pag.desplazamiento)
        pag = Paginacion(pag.pagina, total)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
    return render(request, "compras/ordenes.html", {"filas": filas, "pag": pag, "estados": ESTADOS,
                                                    "estado": estado or ""})


def _pantalla_nueva(request: Request, db: Session, usuario: UsuarioWeb, valores: dict, status: int = 200):
    datos = consultar(
        db, usuario.ctx, accion="Abrir formulario de nueva orden de compra", modulo="compras", tabla="ordenes_compra",
        funcion=lambda: (opciones.proveedores(db), opciones.bodegas(db), opciones.productos_con_stock(db)),
        descripcion=lambda d: f"Abrió el formulario de nueva orden de compra ({len(d[2])} productos)")
    return render(request, "compras/orden_nueva.html", {
        "proveedores": datos[0], "bodegas": datos[1], "productos": datos[2], "valores": valores,
    }, status_code=status)


@router.get("/compras/ordenes/nueva")
def nueva_orden(request: Request, db: Session = Depends(obtener_db),
                usuario: UsuarioWeb = Depends(requiere("compras"))):
    return _pantalla_nueva(request, db, usuario, {})


def leer_items(form: FormData, campos: tuple[str, ...]) -> list[dict]:
    """Filas repetidas del formulario (name="producto_id", name="cantidad", ...)."""
    columnas = [form.getlist(c) for c in campos]
    items = []
    for valores in zip(*columnas):
        fila = {c: str(v).strip() for c, v in zip(campos, valores) if str(v).strip()}
        if fila:
            items.append(fila)
    return items


@router.post("/compras/ordenes/nueva")
def crear_orden(request: Request, form: FormData = Depends(formulario), db: Session = Depends(obtener_db),
                usuario: UsuarioWeb = Depends(requiere("compras"))):
    datos = {
        "proveedor_id": form.get("proveedor_id") or None,
        "bodega_id": form.get("bodega_id") or None,
        "observacion": (form.get("observacion") or "").strip() or None,
        "detalles": leer_items(form, ("producto_id", "cantidad", "costo_unitario")),
    }
    datos = {k: v for k, v in datos.items() if v is not None}
    try:
        modelo = validar(OrdenCompraCrear, datos, usuario.ctx, accion="Crear orden de compra", modulo="compras",
                         tabla="ordenes_compra", operacion="INSERT")
        orden = servicio.crear_orden(db, usuario.ctx, modelo)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
        return _pantalla_nueva(request, db, usuario, {**datos, "detalles": datos.get("detalles", [])}, status=400)
    flash(request, f"Se creó la orden de compra {orden.numero} por $ {orden.total:,.2f}.")
    return redirigir(f"/compras/ordenes/{orden.id}")


@router.get("/compras/ordenes/{orden_id}")
def detalle_orden(request: Request, orden_id: int, db: Session = Depends(obtener_db),
                  usuario: UsuarioWeb = Depends(requiere("compras"))):
    try:
        orden = servicio.obtener_orden(db, usuario.ctx, orden_id)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
        return redirigir("/compras/ordenes")
    return render(request, "compras/orden_detalle.html", {"orden": orden})


@router.post("/compras/ordenes/{orden_id}/recibir")
def recibir(request: Request, orden_id: int, form: FormData = Depends(formulario), db: Session = Depends(obtener_db),
            usuario: UsuarioWeb = Depends(requiere("compras"))):
    try:
        orden = servicio.recibir_orden(db, usuario.ctx, orden_id)
        flash(request, f"Orden {orden.numero} recibida: el stock de {len(orden.detalles)} producto(s) aumentó.")
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
    return redirigir(f"/compras/ordenes/{orden_id}")


@router.post("/compras/ordenes/{orden_id}/anular")
def anular(request: Request, orden_id: int, form: FormData = Depends(formulario), db: Session = Depends(obtener_db),
           usuario: UsuarioWeb = Depends(requiere("compras"))):
    try:
        orden = servicio.anular_orden(db, usuario.ctx, orden_id)
        flash(request, f"Orden {orden.numero} anulada.", "warning")
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
    return redirigir(f"/compras/ordenes/{orden_id}")
