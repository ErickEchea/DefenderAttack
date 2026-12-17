"""Tipos y esquemas Pydantic compartidos."""
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, PlainSerializer

# Montos: Decimal internamente, número (float) en el JSON de respuesta
Dinero = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


class EsquemaSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

class EsquemaEntrada(BaseModel):
    """Base de los esquemas de entrada: rechaza campos no declarados (anti asignación masiva)."""
    model_config = ConfigDict(extra="forbid")

class Mensaje(BaseModel):
    mensaje: str
