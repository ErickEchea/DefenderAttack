from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, EmailStr, Field

from app.core.esquemas import EsquemaEntrada, Dinero, EsquemaSalida


class ProveedorCrear(EsquemaEntrada):
    ruc: str = Field(max_length=13, examples=["1790099988001"])
    razon_social: str = Field(max_length=150)
    contacto: str | None = Field(None, max_length=100)
    telefono: str | None = Field(None, max_length=20)
    correo: EmailStr | None = Field(None, max_length=150)
    direccion: str | None = Field(None, max_length=255)
    activo: bool = True


class ProveedorActualizar(EsquemaEntrada):
    razon_social: str | None = Field(None, max_length=150)
    contacto: str | None = Field(None, max_length=100)
    telefono: str | None = Field(None, max_length=20)
    correo: EmailStr | None = Field(None, max_length=150)
    direccion: str | None = Field(None, max_length=255)
    activo: bool | None = None


class ProveedorSalida(EsquemaSalida):
    id: int
    ruc: str
    razon_social: str
    contacto: str | None
    telefono: str | None
    correo: str | None
    direccion: str | None
    activo: bool
    creado_en: datetime


class DetalleOrdenCrear(EsquemaEntrada):
    producto_id: int
    cantidad: int = Field(gt=0)
    costo_unitario: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class OrdenCompraCrear(EsquemaEntrada):
    proveedor_id: int
    bodega_id: int
    observacion: str | None = Field(None, max_length=255)
    detalles: list[DetalleOrdenCrear] = Field(min_length=1)


class DetalleOrdenSalida(EsquemaSalida):
    id: int
    producto_id: int
    cantidad: int
    costo_unitario: Dinero
    porcentaje_iva: Dinero
    subtotal: Dinero
    impuesto: Dinero


class OrdenCompraSalida(EsquemaSalida):
    id: int
    numero: str
    proveedor_id: int
    bodega_id: int
    usuario_id: int
    fecha_emision: datetime
    fecha_recepcion: datetime | None
    estado: str
    subtotal: Dinero
    impuesto: Dinero
    total: Dinero
    observacion: str | None
    detalles: list[DetalleOrdenSalida]
