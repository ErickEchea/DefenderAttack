from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.core.esquemas import EsquemaEntrada, Dinero, EsquemaSalida


class CategoriaCrear(EsquemaEntrada):
    nombre: str = Field(max_length=80, examples=["Accesorios"])
    descripcion: str | None = Field(None, max_length=255)
    activo: bool = True


class CategoriaActualizar(EsquemaEntrada):
    nombre: str | None = Field(None, max_length=80)
    descripcion: str | None = Field(None, max_length=255)
    activo: bool | None = None


class CategoriaSalida(EsquemaSalida):
    id: int
    nombre: str
    descripcion: str | None
    activo: bool
    creado_en: datetime


class MarcaCrear(EsquemaEntrada):
    nombre: str = Field(max_length=80, examples=["HP"])
    pais_origen: str | None = Field(None, max_length=60)
    activo: bool = True


class MarcaActualizar(EsquemaEntrada):
    nombre: str | None = Field(None, max_length=80)
    pais_origen: str | None = Field(None, max_length=60)
    activo: bool | None = None


class MarcaSalida(EsquemaSalida):
    id: int
    nombre: str
    pais_origen: str | None
    activo: bool
    creado_en: datetime


class ProductoCrear(EsquemaEntrada):
    codigo: str = Field(max_length=30, examples=["PRD-0100"])
    nombre: str = Field(max_length=150)
    descripcion: str | None = None
    categoria_id: int
    marca_id: int | None = None
    precio_compra: Decimal = Field(Decimal("0"), max_digits=12, decimal_places=2)
    precio_venta: Decimal = Field(max_digits=12, decimal_places=2)
    porcentaje_iva: Decimal = Field(Decimal("15"), max_digits=5, decimal_places=2)
    stock_minimo: int = 0
    activo: bool = True


class ProductoActualizar(EsquemaEntrada):
    codigo: str | None = Field(None, max_length=30)
    nombre: str | None = Field(None, max_length=150)
    descripcion: str | None = None
    categoria_id: int | None = None
    marca_id: int | None = None
    precio_compra: Decimal | None = Field(None, max_digits=12, decimal_places=2)
    precio_venta: Decimal | None = Field(None, max_digits=12, decimal_places=2)
    porcentaje_iva: Decimal | None = Field(None, max_digits=5, decimal_places=2)
    stock_minimo: int | None = None
    activo: bool | None = None


class ProductoSalida(EsquemaSalida):
    id: int
    codigo: str
    nombre: str
    descripcion: str | None
    categoria_id: int
    marca_id: int | None
    precio_compra: Dinero
    precio_venta: Dinero
    porcentaje_iva: Dinero
    stock_minimo: int
    activo: bool
    creado_en: datetime
    actualizado_en: datetime | None
