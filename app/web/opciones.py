"""Listas para los <select> de los formularios (solo lectura de catálogos)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modulos.catalogo.modelos import Categoria, Marca, Producto
from app.modulos.compras.modelos import Proveedor
from app.modulos.inventario.modelos import Bodega, Stock
from app.modulos.seguridad.modelos import Rol
from app.modulos.ventas.modelos import Cliente


def categorias(db: Session) -> list[tuple[int, str]]:
    return [(c.id, c.nombre) for c in db.scalars(select(Categoria).where(Categoria.activo).order_by(Categoria.nombre))]


def marcas(db: Session) -> list[tuple[int, str]]:
    return [(m.id, m.nombre) for m in db.scalars(select(Marca).where(Marca.activo).order_by(Marca.nombre))]


def bodegas(db: Session) -> list[tuple[int, str]]:
    return [(b.id, f"{b.codigo} - {b.nombre}") for b in db.scalars(select(Bodega).where(Bodega.activo).order_by(Bodega.codigo))]


def proveedores(db: Session) -> list[tuple[int, str]]:
    return [(p.id, f"{p.razon_social} ({p.ruc})")
            for p in db.scalars(select(Proveedor).where(Proveedor.activo).order_by(Proveedor.razon_social))]


def clientes(db: Session) -> list[tuple[int, str]]:
    return [(c.id, f"{c.identificacion} - {c.nombres} {c.apellidos or ''}".strip())
            for c in db.scalars(select(Cliente).where(Cliente.activo).order_by(Cliente.apellidos, Cliente.nombres))]


def roles(db: Session) -> list[tuple[int, str]]:
    return [(r.id, r.nombre) for r in db.scalars(select(Rol).where(Rol.activo).order_by(Rol.nombre))]


def productos(db: Session) -> list[tuple[int, str]]:
    return [(p.id, f"{p.codigo} - {p.nombre}")
            for p in db.scalars(select(Producto).where(Producto.activo).order_by(Producto.codigo)).unique()]


def productos_con_stock(db: Session) -> list[dict]:
    """Datos de productos para los formularios con JavaScript (precio, IVA y stock por bodega)."""
    existencias: dict[int, dict[int, int]] = {}
    for s in db.scalars(select(Stock)).unique():
        existencias.setdefault(s.producto_id, {})[s.bodega_id] = s.cantidad
    return [
        {"id": p.id, "codigo": p.codigo, "nombre": p.nombre, "precio_venta": float(p.precio_venta),
         "precio_compra": float(p.precio_compra), "porcentaje_iva": float(p.porcentaje_iva),
         "stock": existencias.get(p.id, {})}
        for p in db.scalars(select(Producto).where(Producto.activo).order_by(Producto.codigo)).unique()
    ]
