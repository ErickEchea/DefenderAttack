from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.core.esquemas import EsquemaEntrada, Dinero, EsquemaSalida


class ClienteCrear(EsquemaEntrada):
    tipo_identificacion: Literal["CEDULA", "RUC", "PASAPORTE"] = "CEDULA"
    identificacion: str = Field(max_length=20, examples=["1700000001"])
    nombres: str = Field(max_length=100)
    apellidos: str | None = Field(None, max_length=100)
    correo: EmailStr | None = Field(None, max_length=150)
    telefono: str | None = Field(None, max_length=20)
    direccion: str | None = Field(None, max_length=255)
    activo: bool = True


class ClienteActualizar(EsquemaEntrada):
    nombres: str | None = Field(None, max_length=100)
    apellidos: str | None = Field(None, max_length=100)
    correo: EmailStr | None = Field(None, max_length=150)
    telefono: str | None = Field(None, max_length=20)
    direccion: str | None = Field(None, max_length=255)
    activo: bool | None = None


class ClienteSalida(EsquemaSalida):
    id: int
    tipo_identificacion: str
    identificacion: str
    nombres: str
    apellidos: str | None
    correo: str | None
    telefono: str | None
    direccion: str | None
    activo: bool
    creado_en: datetime
    actualizado_en: datetime | None


class DetalleFacturaCrear(EsquemaEntrada):
    producto_id: int
    cantidad: int = Field(gt=0)
    descuento: Decimal = Field(Decimal("0"), ge=0, max_digits=12, decimal_places=2)


class FacturaCrear(EsquemaEntrada):
    cliente_id: int
    bodega_id: int = 1
    observacion: str | None = Field(None, max_length=255)
    detalles: list[DetalleFacturaCrear] = Field(min_length=1)


class DetalleFacturaSalida(EsquemaSalida):
    id: int
    producto_id: int
    cantidad: int
    precio_unitario: Dinero
    descuento: Dinero
    porcentaje_iva: Dinero
    subtotal: Dinero
    impuesto: Dinero


class PagoCrear(EsquemaEntrada):
    metodo: Literal["EFECTIVO", "TARJETA", "TRANSFERENCIA"]
    monto: Decimal = Field(max_digits=12, decimal_places=2)
    referencia: str | None = Field(None, max_length=100)


class PagoSalida(EsquemaSalida):
    id: int
    factura_id: int
    metodo: str
    monto: Dinero
    referencia: str | None
    usuario_id: int | None
    fecha_pago: datetime


class FacturaSalida(EsquemaSalida):
    id: int
    numero: str
    cliente_id: int
    usuario_id: int
    bodega_id: int
    fecha_emision: datetime
    subtotal: Dinero
    impuesto: Dinero
    total: Dinero
    estado: str
    observacion: str | None
    detalles: list[DetalleFacturaSalida]
    pagos: list[PagoSalida]
