from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.core.esquemas import EsquemaEntrada, EsquemaSalida


class BodegaCrear(EsquemaEntrada):
    codigo: str = Field(max_length=20, examples=["BOD-03"])
    nombre: str = Field(max_length=100)
    direccion: str | None = Field(None, max_length=255)
    activo: bool = True


class BodegaActualizar(EsquemaEntrada):
    codigo: str | None = Field(None, max_length=20)
    nombre: str | None = Field(None, max_length=100)
    direccion: str | None = Field(None, max_length=255)
    activo: bool | None = None


class BodegaSalida(EsquemaSalida):
    id: int
    codigo: str
    nombre: str
    direccion: str | None
    activo: bool
    creado_en: datetime


class StockSalida(EsquemaSalida):
    id: int
    producto_id: int
    producto_codigo: str
    producto_nombre: str
    bodega_id: int
    bodega_codigo: str
    cantidad: int
    actualizado_en: datetime


class AjusteCrear(EsquemaEntrada):
    producto_id: int
    bodega_id: int
    cantidad: int = Field(description="Positivo para aumentar, negativo para disminuir", examples=[5])
    observacion: str = Field(max_length=255, examples=["Conteo físico"])

    @field_validator("cantidad")
    @classmethod
    def distinto_de_cero(cls, valor: int) -> int:
        if valor == 0:
            raise ValueError("la cantidad del ajuste no puede ser 0")
        return valor


class MovimientoSalida(EsquemaSalida):
    id: int
    producto_id: int
    bodega_id: int
    tipo: str
    cantidad: int
    stock_anterior: int
    stock_resultante: int
    referencia_tipo: str
    referencia_id: int | None
    observacion: str | None
    usuario_id: int | None
    fecha_hora: datetime
