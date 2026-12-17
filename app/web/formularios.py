"""Lectura y validación de formularios HTML con los mismos esquemas Pydantic de la API.

Si la validación falla, el error se registra en auditoria.log_errores (catch) y se
lanza la misma HTTPException que produce auditar(), para que la pantalla muestre un
mensaje amigable.
"""
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from app.core.auditoria import ContextoAuditoria, auditar, registrar_error
from app.core.errores import a_http, analizar_excepcion


@dataclass
class Campo:
    nombre: str
    etiqueta: str
    tipo: str = "text"            # text | email | number | textarea | select | checkbox | password
    requerido: bool = False
    opciones: Callable[[Session], list[tuple[Any, str]]] | list[tuple[Any, str]] | None = None
    attrs: dict = field(default_factory=dict)
    solo_crear: bool = False      # no se puede modificar al editar
    ayuda: str | None = None
    ancho: int = 6                # columnas de Bootstrap (de 12)


def leer_formulario(form: FormData, campos: list[Campo], *, creando: bool) -> dict:
    """Convierte el formulario en un dict para el esquema Pydantic."""
    datos: dict[str, Any] = {}
    for campo in campos:
        if campo.solo_crear and not creando:
            continue
        if campo.tipo == "checkbox":
            datos[campo.nombre] = campo.nombre in form
            continue
        valor = str(form.get(campo.nombre) or "").strip()
        if valor:
            datos[campo.nombre] = valor
        elif not creando:
            datos[campo.nombre] = None   # al editar, vaciar un campo opcional lo deja en NULL
    return datos


def validar(esquema: type[BaseModel], datos: dict, ctx: ContextoAuditoria, *, accion: str, modulo: str,
            tabla: str | None, operacion: str, registro_id: Any = None) -> BaseModel:
    try:
        return esquema.model_validate(datos)
    except ValidationError as exc:
        id_error = registrar_error(ctx, accion=accion, modulo=modulo, tabla=tabla, operacion=operacion, exc=exc,
                                   datos_entrada=datos, registro_id=registro_id)
        raise a_http(analizar_excepcion(exc), id_error) from exc


def consultar(db: Session, ctx: ContextoAuditoria, *, accion: str, modulo: str, tabla: str | None,
              funcion: Callable[[], Any], descripcion: Callable[[Any], str] | None = None) -> Any:
    """Ejecuta una lectura dentro de auditar() (operación SELECT)."""
    with auditar(db, ctx, accion=accion, modulo=modulo, tabla=tabla, operacion="SELECT") as op:
        resultado = funcion()
        if descripcion:
            op.accion_realizada = descripcion(resultado)
    return resultado


def opciones_de(campo: Campo, db: Session) -> list[tuple[Any, str]]:
    if campo.opciones is None:
        return []
    return campo.opciones(db) if callable(campo.opciones) else list(campo.opciones)


__all__ = ["Campo", "HTTPException", "consultar", "leer_formulario", "opciones_de", "validar"]
