"""Módulo inventario: stock por bodega, kardex, ajuste de stock y bodegas."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from app.core.errores import mensaje_de
from app.database import obtener_db
from app.modulos.inventario import servicio
from app.modulos.inventario.esquemas import AjusteCrear, BodegaActualizar, BodegaCrear
from app.web import opciones
from app.web.formularios import Campo, consultar, validar
from app.web.plantillas import Paginacion, entero, redirigir, render
from app.web.routers._crud_web import Columna, PantallaCrud, registrar_crud_web
from app.web.sesion import UsuarioWeb, flash, formulario, requiere

router = APIRouter(include_in_schema=False)

registrar_crud_web(router, PantallaCrud(
    ruta="/inventario/bodegas", titulo="Bodegas", singular="bodega", icono="bi-building", femenino=True,
    recurso=servicio.RECURSO_BODEGAS, esquema_crear=BodegaCrear, esquema_actualizar=BodegaActualizar,
    area_ver="inventario", area_editar="inventario",
    columnas=[
        Columna("Código", lambda b: b.codigo, "codigo"),
        Columna("Nombre", lambda b: b.nombre),
        Columna("Dirección", lambda b: b.direccion or ""),
        Columna("Activo", lambda b: b.activo, "bool"),
    ],
    campos=[
        Campo("codigo", "Código", requerido=True, attrs={"maxlength": 20, "placeholder": "BOD-03"}, ancho=4),
        Campo("nombre", "Nombre", requerido=True, attrs={"maxlength": 100}, ancho=8),
        Campo("direccion", "Dirección", attrs={"maxlength": 255}, ancho=12),
        Campo("activo", "Activo", "checkbox", ancho=12),
    ],
))

TIPOS_MOVIMIENTO = ("ENTRADA", "SALIDA", "AJUSTE_POSITIVO", "AJUSTE_NEGATIVO")

CLAVE_FILTROS_STOCK = "filtros:/inventario/stock"   # mismo estilo que "buscar:{ruta}" en _crud_web.py


@router.get("/inventario/stock")
def stock(request: Request, pagina: str | None = None, db: Session = Depends(obtener_db),
          usuario: UsuarioWeb = Depends(requiere("inventario"))):
    # Los filtros viajan por POST y se guardan en la sesión; nunca en la URL
    filtros = request.session.get(CLAVE_FILTROS_STOCK) or {}
    bodega_id = entero(filtros.get("bodega_id"))
    buscar = filtros.get("buscar") or None
    bajo = bool(filtros.get("bajo"))
    pag = Paginacion(entero(pagina, 1), 0, por_pagina=20)
    filas: list = []
    try:
        filas, total = servicio.listar_stock(db, usuario.ctx, bodega_id=bodega_id, buscar=buscar,
                                             solo_bajo=bajo, limite=pag.por_pagina,
                                             desplazamiento=pag.desplazamiento)
        pag = Paginacion(pag.pagina, total, por_pagina=20)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
    return render(request, "inventario/stock.html", {
        "filas": filas, "pag": pag, "bodegas": opciones.bodegas(db),
        "filtros": {"bodega_id": bodega_id, "buscar": buscar or "", "bajo": bajo},
    })


@router.post("/inventario/stock")
def stock_filtrar(request: Request, form: FormData = Depends(formulario),
                  usuario: UsuarioWeb = Depends(requiere("inventario"))):
    request.session[CLAVE_FILTROS_STOCK] = {
        "bodega_id": (form.get("bodega_id") or "").strip(),
        "buscar": (form.get("buscar") or "").strip()[:100],
        "bajo": bool(form.get("bajo")),
    }
    return redirigir("/inventario/stock")   # PRG: la URL queda limpia


@router.post("/inventario/stock/limpiar")
def stock_limpiar(request: Request, form: FormData = Depends(formulario),
                  usuario: UsuarioWeb = Depends(requiere("inventario"))):
    request.session[CLAVE_FILTROS_STOCK] = {}
    return redirigir("/inventario/stock")


@router.get("/inventario/movimientos")
def movimientos(request: Request, bodega_id: str | None = None, producto_id: str | None = None,
                tipo: str | None = None, pagina: str | None = None, db: Session = Depends(obtener_db),
                usuario: UsuarioWeb = Depends(requiere("inventario"))):
    pag = Paginacion(entero(pagina, 1), 0, por_pagina=20)
    filas: list = []
    try:
        filas, total = servicio.listar_movimientos(
            db, usuario.ctx, bodega_id=entero(bodega_id), producto_id=entero(producto_id),
            tipo=tipo if tipo in TIPOS_MOVIMIENTO else None, limite=pag.por_pagina,
            desplazamiento=pag.desplazamiento)
        pag = Paginacion(pag.pagina, total, por_pagina=20)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
    return render(request, "inventario/movimientos.html", {
        "filas": filas, "pag": pag, "bodegas": opciones.bodegas(db), "productos": opciones.productos(db),
        "tipos": TIPOS_MOVIMIENTO,
        "filtros": {"bodega_id": entero(bodega_id), "producto_id": entero(producto_id), "tipo": tipo or ""},
    })


def _pantalla_ajuste(request: Request, db: Session, usuario: UsuarioWeb, valores: dict, status: int = 200):
    datos = consultar(db, usuario.ctx, accion="Abrir formulario de ajuste de stock", modulo="inventario",
                      tabla="stock", funcion=lambda: (opciones.productos_con_stock(db), opciones.bodegas(db)),
                      descripcion=lambda d: f"Abrió el formulario de ajuste de stock ({len(d[0])} productos)")
    return render(request, "inventario/ajuste.html", {"productos": datos[0], "bodegas": datos[1],
                                                      "valores": valores}, status_code=status)


@router.get("/inventario/ajuste")
def ajuste(request: Request, db: Session = Depends(obtener_db), usuario: UsuarioWeb = Depends(requiere("inventario"))):
    return _pantalla_ajuste(request, db, usuario, {})


@router.post("/inventario/ajuste")
def guardar_ajuste(request: Request, form: FormData = Depends(formulario), db: Session = Depends(obtener_db),
                   usuario: UsuarioWeb = Depends(requiere("inventario"))):
    datos = {k: (form.get(k) or "").strip() or None for k in ("producto_id", "bodega_id", "observacion")}
    cantidad = entero(form.get("cantidad"))
    if form.get("sentido") == "restar" and cantidad is not None:
        cantidad = -abs(cantidad)
    datos["cantidad"] = cantidad if cantidad is not None else form.get("cantidad")
    datos = {k: v for k, v in datos.items() if v is not None}
    try:
        modelo = validar(AjusteCrear, datos, usuario.ctx, accion="Ajustar stock", modulo="inventario",
                         tabla="stock", operacion="UPDATE")
        mov = servicio.ajustar_stock(db, usuario.ctx, modelo)
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
        return _pantalla_ajuste(request, db, usuario, dict(form), status=400)
    flash(request, f"Ajuste registrado: el stock pasó de {mov.stock_anterior} a {mov.stock_resultante}.")
    return redirigir("/inventario/movimientos")
