"""Módulo catálogo: CRUD de categorías, marcas y productos (edición solo administrador)."""
from fastapi import APIRouter

from app.modulos.catalogo.esquemas import (
    CategoriaActualizar, CategoriaCrear, MarcaActualizar, MarcaCrear, ProductoActualizar, ProductoCrear,
)
from app.modulos.catalogo.servicio import RECURSO_CATEGORIAS, RECURSO_MARCAS, RECURSO_PRODUCTOS
from app.web import opciones
from app.web.formularios import Campo
from app.web.routers._crud_web import Columna, PantallaCrud, registrar_crud_web

router = APIRouter(include_in_schema=False)

ACTIVO = Campo("activo", "Activo", "checkbox", ancho=12)

registrar_crud_web(router, PantallaCrud(
    ruta="/catalogo/productos", titulo="Productos", singular="producto", icono="bi-box-seam",
    recurso=RECURSO_PRODUCTOS, esquema_crear=ProductoCrear, esquema_actualizar=ProductoActualizar,
    area_ver="catalogo", area_editar="catalogo_editar",
    columnas=[
        Columna("Código", lambda p: p.codigo, "codigo"),
        Columna("Nombre", lambda p: p.nombre),
        Columna("Categoría", lambda p: p.categoria.nombre if p.categoria else ""),
        Columna("Marca", lambda p: p.marca.nombre if p.marca else ""),
        Columna("P. venta", lambda p: p.precio_venta, "dinero"),
        Columna("IVA %", lambda p: p.porcentaje_iva, "numero"),
        Columna("Stock mín.", lambda p: p.stock_minimo, "numero"),
        Columna("Activo", lambda p: p.activo, "bool"),
    ],
    campos=[
        Campo("codigo", "Código", requerido=True, attrs={"maxlength": 30, "placeholder": "PRD-0100"}, ancho=4),
        Campo("nombre", "Nombre", requerido=True, attrs={"maxlength": 150}, ancho=8),
        Campo("categoria_id", "Categoría", "select", requerido=True, opciones=opciones.categorias, ancho=6),
        Campo("marca_id", "Marca", "select", opciones=opciones.marcas, ancho=6),
        Campo("precio_compra", "Precio de compra", "number", attrs={"min": 0, "step": "0.01"}, ancho=3),
        Campo("precio_venta", "Precio de venta", "number", requerido=True, attrs={"min": "0.01", "step": "0.01"},
              ancho=3),
        Campo("porcentaje_iva", "IVA (%)", "number", attrs={"min": 0, "max": 100, "step": "0.01"}, ancho=3),
        Campo("stock_minimo", "Stock mínimo", "number", attrs={"min": 0, "step": 1}, ancho=3),
        Campo("descripcion", "Descripción", "textarea", ancho=12),
        ACTIVO,
    ],
))

registrar_crud_web(router, PantallaCrud(
    ruta="/catalogo/categorias", titulo="Categorías", singular="categoría", icono="bi-tags", femenino=True,
    recurso=RECURSO_CATEGORIAS, esquema_crear=CategoriaCrear, esquema_actualizar=CategoriaActualizar,
    area_ver="catalogo", area_editar="catalogo_editar",
    columnas=[
        Columna("Nombre", lambda c: c.nombre),
        Columna("Descripción", lambda c: c.descripcion or ""),
        Columna("Activo", lambda c: c.activo, "bool"),
    ],
    campos=[
        Campo("nombre", "Nombre", requerido=True, attrs={"maxlength": 80, "minlength": 2}),
        Campo("descripcion", "Descripción", attrs={"maxlength": 255}),
        ACTIVO,
    ],
))

registrar_crud_web(router, PantallaCrud(
    ruta="/catalogo/marcas", titulo="Marcas", singular="marca", icono="bi-award", femenino=True,
    recurso=RECURSO_MARCAS, esquema_crear=MarcaCrear, esquema_actualizar=MarcaActualizar,
    area_ver="catalogo", area_editar="catalogo_editar",
    columnas=[
        Columna("Nombre", lambda m: m.nombre),
        Columna("País de origen", lambda m: m.pais_origen or ""),
        Columna("Activo", lambda m: m.activo, "bool"),
    ],
    campos=[
        Campo("nombre", "Nombre", requerido=True, attrs={"maxlength": 80, "minlength": 2}),
        Campo("pais_origen", "País de origen", attrs={"maxlength": 60}),
        ACTIVO,
    ],
))
