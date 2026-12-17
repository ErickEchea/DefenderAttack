"""Módulo ventas: clientes, nueva factura (totales en vivo), listado, detalle, pagos y anulación."""
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from app.core.errores import mensaje_de
from app.database import obtener_db
from app.modulos.ventas import servicio
from app.modulos.ventas.esquemas import ClienteActualizar, ClienteCrear, FacturaCrear, PagoCrear
from app.web import opciones
from app.web.formularios import Campo, consultar, validar
from app.web.plantillas import Paginacion, entero, redirigir, render
from app.web.routers._crud_web import Columna, PantallaCrud, registrar_crud_web
from app.web.routers.compras import leer_items
from app.web.sesion import UsuarioWeb, flash, formulario, requiere

router = APIRouter(include_in_schema=False)

registrar_crud_web(router, PantallaCrud(
    ruta="/ventas/clientes", titulo="Clientes", singular="cliente", icono="bi-people",
    recurso=servicio.RECURSO_CLIENTES, esquema_crear=ClienteCrear, esquema_actualizar=ClienteActualizar,
    area_ver="ventas", area_editar="ventas",
    columnas=[
        Columna("Tipo", lambda c: c.tipo_identificacion),
        Columna("Identificación", lambda c: c.identificacion, "codigo"),
        Columna("Nombres", lambda c: c.nombres),
        Columna("Apellidos", lambda c: c.apellidos or ""),
        Columna("Correo", lambda c: c.correo or ""),
        Columna("Teléfono", lambda c: c.telefono or ""),
        Columna("Activo", lambda c: c.activo, "bool"),
    ],
    campos=[
        Campo("tipo_identificacion", "Tipo de identificación", "select", requerido=True, solo_crear=True,
              opciones=[("CEDULA", "Cédula"), ("RUC", "RUC"), ("PASAPORTE", "Pasaporte")], ancho=4),
        Campo("identificacion", "Identificación", requerido=True, solo_crear=True,
              attrs={"maxlength": 20, "pattern": "[A-Z0-9]{5,20}",
                     "title": "Cédula 10 dígitos, RUC 13 dígitos, pasaporte 5-20 letras mayúsculas o números"},
              ayuda="Cédula: 10 dígitos · RUC: 13 dígitos · Pasaporte: 5 a 20 caracteres", ancho=4),
        Campo("telefono", "Teléfono", attrs={"maxlength": 20}, ancho=4),
        Campo("nombres", "Nombres", requerido=True, attrs={"maxlength": 100}),
        Campo("apellidos", "Apellidos", attrs={"maxlength": 100}),
        Campo("correo", "Correo", "email", attrs={"maxlength": 150}),
        Campo("direccion", "Dirección", attrs={"maxlength": 255}),
        Campo("activo", "Activo", "checkbox", ancho=12),
    ],
))

ESTADOS = ("EMITIDA", "PAGADA", "ANULADA")
METODOS = (("EFECTIVO", "Efectivo"), ("TARJETA", "Tarjeta"), ("TRANSFERENCIA", "Transferencia"))

# Los filtros del listado viven en la sesión: el término y el estado viajan por POST, nunca en la URL.
CLAVE_BUSCAR = "buscar:/ventas/facturas"
CLAVE_ESTADO = "estado:/ventas/facturas"


@router.get("/ventas/facturas")
def facturas(request: Request, pagina: str | None = None,
             db: Session = Depends(obtener_db), usuario: UsuarioWeb = Depends(requiere("ventas"))):
    buscar = request.session.get(CLAVE_BUSCAR)
    estado = request.session.get(CLAVE_ESTADO)
    pag = Paginacion(entero(pagina, 1), 0)
    filas: list = []
    try:
        filas, total = servicio.listar_facturas(db, usuario.ctx, estado=estado if estado in ESTADOS else None,
                                                buscar=buscar or None, limite=pag.por_pagina,
                                                desplazamiento=pag.desplazamiento)
        pag = Paginacion(pag.pagina, total)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
    return render(request, "ventas/facturas.html", {"filas": filas, "pag": pag, "estados": ESTADOS,
                                                    "estado": estado or "", "buscar": buscar or ""})


@router.post("/ventas/facturas")
def buscar_facturas(request: Request, form: FormData = Depends(formulario),
                    usuario: UsuarioWeb = Depends(requiere("ventas"))):
    estado = (form.get("estado") or "").strip()
    request.session[CLAVE_BUSCAR] = (form.get("buscar") or "").strip()[:100]
    request.session[CLAVE_ESTADO] = estado if estado in ESTADOS else ""
    return redirigir("/ventas/facturas")


@router.post("/ventas/facturas/limpiar")
def limpiar_busqueda_facturas(request: Request, form: FormData = Depends(formulario),
                              usuario: UsuarioWeb = Depends(requiere("ventas"))):
    request.session[CLAVE_BUSCAR] = ""
    request.session[CLAVE_ESTADO] = ""
    return redirigir("/ventas/facturas")


def _pantalla_nueva(request: Request, db: Session, usuario: UsuarioWeb, valores: dict, status: int = 200):
    datos = consultar(
        db, usuario.ctx, accion="Abrir formulario de nueva factura", modulo="ventas", tabla="facturas",
        funcion=lambda: (opciones.clientes(db), opciones.bodegas(db), opciones.productos_con_stock(db)),
        descripcion=lambda d: f"Abrió el formulario de nueva factura ({len(d[0])} clientes, {len(d[2])} productos)")
    return render(request, "ventas/factura_nueva.html", {
        "clientes": datos[0], "bodegas": datos[1], "productos": datos[2], "valores": valores,
    }, status_code=status)


@router.get("/ventas/facturas/nueva")
def nueva_factura(request: Request, cliente_id: str | None = None, db: Session = Depends(obtener_db),
                  usuario: UsuarioWeb = Depends(requiere("ventas"))):
    return _pantalla_nueva(request, db, usuario, {"cliente_id": entero(cliente_id)})


@router.post("/ventas/facturas/nueva")
def crear_factura(request: Request, form: FormData = Depends(formulario), db: Session = Depends(obtener_db),
                  usuario: UsuarioWeb = Depends(requiere("ventas"))):
    datos = {
        "cliente_id": form.get("cliente_id") or None,
        "bodega_id": form.get("bodega_id") or None,
        "observacion": (form.get("observacion") or "").strip() or None,
        "detalles": leer_items(form, ("producto_id", "cantidad", "descuento")),
    }
    datos = {k: v for k, v in datos.items() if v is not None}
    try:
        modelo = validar(FacturaCrear, datos, usuario.ctx, accion="Crear factura", modulo="ventas",
                         tabla="facturas", operacion="INSERT")
        factura = servicio.crear_factura(db, usuario.ctx, modelo)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
        return _pantalla_nueva(request, db, usuario, {**datos, "detalles": datos.get("detalles", [])}, status=400)
    flash(request, f"Se emitió la factura {factura.numero} por $ {factura.total:,.2f}.")
    return redirigir(f"/ventas/facturas/{factura.id}")


@router.get("/ventas/facturas/{factura_id}")
def detalle_factura(request: Request, factura_id: int, db: Session = Depends(obtener_db),
                    usuario: UsuarioWeb = Depends(requiere("ventas"))):
    try:
        factura = servicio.obtener_factura(db, usuario.ctx, factura_id)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
        return redirigir("/ventas/facturas")
    return render(request, "ventas/factura_detalle.html", {
        "factura": factura, "saldo": servicio.saldo_factura(factura), "metodos": METODOS,
    })


@router.post("/ventas/facturas/{factura_id}/pagos")
def registrar_pago(request: Request, factura_id: int, form: FormData = Depends(formulario),
                   db: Session = Depends(obtener_db), usuario: UsuarioWeb = Depends(requiere("ventas"))):
    datos = {k: (form.get(k) or "").strip() for k in ("metodo", "monto", "referencia")}
    datos = {k: v for k, v in datos.items() if v}
    try:
        modelo = validar(PagoCrear, datos, usuario.ctx, accion=f"Registrar pago en factura #{factura_id}",
                         modulo="ventas", tabla="pagos", operacion="INSERT", registro_id=factura_id)
        pago = servicio.registrar_pago(db, usuario.ctx, factura_id, modelo)
        flash(request, f"Pago de $ {Decimal(pago.monto):,.2f} registrado.")
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
    return redirigir(f"/ventas/facturas/{factura_id}")


@router.post("/ventas/facturas/{factura_id}/anular")
def anular_factura(request: Request, factura_id: int, form: FormData = Depends(formulario),
                   db: Session = Depends(obtener_db), usuario: UsuarioWeb = Depends(requiere("ventas"))):
    try:
        factura = servicio.anular_factura(db, usuario.ctx, factura_id)
        flash(request, f"Factura {factura.numero} anulada; el stock fue devuelto.", "warning")
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
    return redirigir(f"/ventas/facturas/{factura_id}")