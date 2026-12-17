"""Excepciones de negocio y traducción de cualquier excepción a un mensaje amigable.

El mensaje técnico (texto de PostgreSQL, traza) se guarda en auditoria.log_errores;
al usuario solo se le devuelve `mensaje_usuario`, redactado en español claro.
"""
import re
from dataclasses import dataclass

from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.exc import DBAPIError


class ErrorNegocio(Exception):
    """Regla de negocio incumplida (stock insuficiente, estado inválido, etc.)."""

    def __init__(self, mensaje: str, status: int = 400, codigo: str = "REGLA_NEGOCIO"):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.status = status
        self.codigo = codigo


class NoEncontrado(ErrorNegocio):
    def __init__(self, entidad: str, identificador):
        super().__init__(f"No existe {entidad} con id {identificador}", 404, "NO_ENCONTRADO")


class AccesoDenegado(ErrorNegocio):
    def __init__(self, modulo: str):
        super().__init__(f"Acceso denegado: su rol no tiene permiso para el módulo {modulo}", 403, "ACCESO_DENEGADO")
        self.modulo = modulo


class CsrfInvalido(ErrorNegocio):
    def __init__(self):
        super().__init__("El formulario expiró o no es válido. Recargue la página e intente de nuevo.",
                         403, "CSRF_INVALIDO")


class IpNoAutorizada(ErrorNegocio):
    def __init__(self, ip: str | None = None):
        super().__init__(
            "Acceso denegado: su dirección IP no está autorizada para acceder a rutas administrativas.",
            403,
            "IP_NO_AUTORIZADA",
        )
        self.ip = ip


# SQLSTATE de PostgreSQL -> (código HTTP, mensaje genérico)
_SQLSTATE = {
    "23505": (409, "Ya existe un registro con esos datos"),
    "23503": (409, "El dato relacionado no existe"),
    "23001": (409, "No se puede eliminar porque tiene registros relacionados"),
    "23514": (422, "Los datos no cumplen las reglas de validación"),
    "23502": (422, "Falta un dato obligatorio"),
    "22001": (422, "Un texto excede la longitud permitida"),
    "22P02": (422, "Formato de dato inválido"),
    "22003": (422, "Valor numérico fuera de rango"),
    "40001": (409, "Conflicto de concurrencia, intente de nuevo"),
    "40P01": (409, "Bloqueo mutuo detectado, intente de nuevo"),
}

# Nombre de la restricción -> mensaje para el usuario
_RESTRICCIONES = {
    "uq_roles_nombre": "Ya existe un rol con ese nombre",
    "ck_roles_nombre_mayusculas": "El nombre del rol debe escribirse en mayúsculas",
    "uq_usuarios_nombre_usuario": "Ya existe un usuario con ese nombre de usuario",
    "uq_usuarios_correo": "Ya existe un usuario con ese correo",
    "ck_usuarios_nombre_usuario": "El nombre de usuario solo admite minúsculas, números, punto y guion bajo (3 a 50 caracteres)",
    "ck_usuarios_correo": "El correo no tiene un formato válido",
    "pk_usuario_rol": "El usuario ya tiene ese rol",
    "uq_categorias_nombre": "Ya existe una categoría con ese nombre",
    "ck_categorias_nombre": "El nombre de la categoría debe tener al menos 2 caracteres",
    "uq_marcas_nombre": "Ya existe una marca con ese nombre",
    "ck_marcas_nombre": "El nombre de la marca debe tener al menos 2 caracteres",
    "uq_productos_codigo": "Ya existe un producto con ese código",
    "ck_productos_precio_compra": "El precio de compra no puede ser negativo",
    "ck_productos_precio_venta": "El precio de venta debe ser mayor que cero",
    "ck_productos_iva": "El IVA debe estar entre 0 y 100",
    "ck_productos_stock_minimo": "El stock mínimo no puede ser negativo",
    "uq_bodegas_codigo": "Ya existe una bodega con ese código",
    "uq_bodegas_nombre": "Ya existe una bodega con ese nombre",
    "ck_stock_cantidad_no_negativa": "No hay stock suficiente para completar la operación",
    "uq_proveedores_ruc": "Ya existe un proveedor con ese RUC",
    "ck_proveedores_ruc": "El RUC debe tener exactamente 13 dígitos",
    "ck_proveedores_correo": "El correo del proveedor no tiene un formato válido",
    "uq_detalle_orden_producto": "Un producto está repetido en la orden de compra",
    "uq_clientes_identificacion": "Ya existe un cliente con esa identificación",
    "ck_clientes_identificacion": ("La identificación no es válida: la cédula lleva 10 dígitos, el RUC 13 dígitos "
                                   "y el pasaporte de 5 a 20 letras mayúsculas o números"),
    "ck_clientes_correo": "El correo del cliente no tiene un formato válido",
    "uq_detalle_factura_producto": "Un producto está repetido en la factura",
    "ck_detalle_factura_descuento": "El descuento no puede ser negativo ni mayor que el valor de la línea",
    "ck_pagos_monto": "El monto del pago debe ser mayor que cero",
}

# Columna de llave foránea -> mensaje cuando el valor referenciado no existe
_REFERENCIAS = {
    "cliente_id": "El cliente seleccionado no existe",
    "categoria_id": "La categoría seleccionada no existe",
    "marca_id": "La marca seleccionada no existe",
    "producto_id": "El producto seleccionado no existe",
    "bodega_id": "La bodega seleccionada no existe",
    "proveedor_id": "El proveedor seleccionado no existe",
    "usuario_id": "El usuario indicado no existe",
    "rol_id": "El rol seleccionado no existe",
    "factura_id": "La factura indicada no existe",
    "orden_compra_id": "La orden de compra indicada no existe",
}

_TABLAS = {
    "productos": "productos", "detalle_factura": "facturas", "detalle_orden_compra": "órdenes de compra",
    "stock": "el inventario", "movimientos_inventario": "el kardex de inventario", "facturas": "facturas",
    "ordenes_compra": "órdenes de compra", "pagos": "pagos", "usuario_rol": "asignaciones de roles",
}

# Tipos de error de Pydantic -> plantilla en español
_VALIDACIONES = {
    "missing": "es obligatorio",
    "string_too_short": "debe tener al menos {min_length} caracteres",
    "string_too_long": "admite como máximo {max_length} caracteres",
    "greater_than": "debe ser mayor que {gt}",
    "greater_than_equal": "debe ser mayor o igual que {ge}",
    "less_than": "debe ser menor que {lt}",
    "less_than_equal": "debe ser menor o igual que {le}",
    "int_parsing": "debe ser un número entero",
    "int_type": "debe ser un número entero",
    "decimal_parsing": "debe ser un número",
    "decimal_type": "debe ser un número",
    "float_parsing": "debe ser un número",
    "decimal_max_places": "admite como máximo {decimal_places} decimales",
    "decimal_max_digits": "tiene demasiados dígitos",
    "literal_error": "tiene un valor no permitido",
    "bool_parsing": "debe ser verdadero o falso",
    "too_short": "debe tener al menos {min_length} elemento(s)",
    "string_type": "es obligatorio",
}

_ETIQUETAS = {
    "contrasena": "Contraseña", "nombre_usuario": "Usuario", "nombre_completo": "Nombre completo",
    "correo": "Correo", "identificacion": "Identificación", "tipo_identificacion": "Tipo de identificación",
    "nombres": "Nombres", "apellidos": "Apellidos", "cantidad": "Cantidad", "precio_venta": "Precio de venta",
    "precio_compra": "Precio de compra", "porcentaje_iva": "IVA", "stock_minimo": "Stock mínimo",
    "costo_unitario": "Costo unitario", "descuento": "Descuento", "monto": "Monto", "detalles": "Productos",
    "categoria_id": "Categoría", "marca_id": "Marca", "cliente_id": "Cliente", "proveedor_id": "Proveedor",
    "bodega_id": "Bodega", "producto_id": "Producto", "codigo": "Código", "nombre": "Nombre", "ruc": "RUC",
    "razon_social": "Razón social", "metodo": "Método de pago", "observacion": "Observación",
}


def mensaje_validacion(errores: list[dict]) -> str:
    """Convierte los errores de Pydantic en frases en español."""
    frases = []
    for e in errores:
        loc = [str(p) for p in e.get("loc", ()) if p not in ("body", "query", "path")]
        campo = next((p for p in reversed(loc) if not p.isdigit()), "dato")
        etiqueta = _ETIQUETAS.get(campo, campo.replace("_", " ").capitalize())
        numero = next((p for p in loc if p.isdigit()), None)
        if numero is not None:
            etiqueta = f"{etiqueta} (línea {int(numero) + 1})"
        plantilla = _VALIDACIONES.get(e.get("type", ""))
        if plantilla:
            try:
                texto = plantilla.format(**(e.get("ctx") or {}))
            except (KeyError, IndexError):
                texto = plantilla
        elif e.get("type") == "value_error" and campo == "correo":
            texto = "no tiene un formato válido"
        else:
            texto = str(e.get("msg", "no es válido")).replace("Value error, ", "")
        frases.append(f"{etiqueta}: {texto}")
    return "; ".join(frases) or "Datos de entrada inválidos"


@dataclass
class InfoError:
    status: int
    codigo: str | None
    mensaje: str          # mensaje técnico/original (se guarda en la bitácora)
    mensaje_usuario: str  # mensaje amigable que se devuelve al usuario
    detalle: str | None
    tipo: str


def _mensaje_bd(sqlstate: str | None, primario: str, detalle: str | None, restriccion: str | None) -> str:
    if sqlstate in ("23001", "23503") and primario.startswith("update or delete"):
        tabla = re.search(r'on table "(\w+)"\s*$', primario)
        donde = _TABLAS.get(tabla.group(1), tabla.group(1)) if tabla else "otros registros"
        return f"No se puede eliminar este registro porque está siendo usado en {donde}"
    if sqlstate == "23503" and detalle:
        columna = re.search(r"Key \((\w+)\)", detalle)
        if columna and columna.group(1) in _REFERENCIAS:
            return _REFERENCIAS[columna.group(1)]
    if restriccion and restriccion in _RESTRICCIONES:
        return _RESTRICCIONES[restriccion]
    return _SQLSTATE.get(sqlstate, (500, "Ocurrió un error al guardar en la base de datos"))[1]


def analizar_excepcion(exc: BaseException) -> InfoError:
    """Extrae código, mensaje técnico, mensaje amigable y tipo de cualquier excepción."""
    if isinstance(exc, ErrorNegocio):
        return InfoError(exc.status, exc.codigo, exc.mensaje, exc.mensaje, None, type(exc).__name__)

    if isinstance(exc, HTTPException):
        texto = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        return InfoError(exc.status_code, f"HTTP_{exc.status_code}", texto, texto, None, "HTTPException")

    if isinstance(exc, (RequestValidationError, ValidationError)):
        texto = mensaje_validacion(exc.errors())
        return InfoError(422, "VALIDACION", texto, texto, None, type(exc).__name__)

    if isinstance(exc, DBAPIError):
        original = exc.orig
        sqlstate = getattr(original, "sqlstate", None)
        diag = getattr(original, "diag", None)
        primario = getattr(diag, "message_primary", None) or str(original).strip()
        detalle = getattr(diag, "message_detail", None)
        restriccion = getattr(diag, "constraint_name", None)
        status = _SQLSTATE.get(sqlstate, (500, ""))[0]
        amigable = _mensaje_bd(sqlstate, primario, detalle, restriccion)
        tipo = f"{type(exc).__name__} ({type(original).__module__}.{type(original).__name__})"
        return InfoError(status, sqlstate, primario, amigable, detalle, tipo)

    return InfoError(500, "ERROR_INTERNO", str(exc) or type(exc).__name__,
                     "Ocurrió un error inesperado. Intente de nuevo o contacte al administrador.", None,
                     f"{type(exc).__module__}.{type(exc).__name__}")


def a_http(info: InfoError, id_error: int | None) -> HTTPException:
    return HTTPException(
        status_code=info.status,
        detail={"mensaje": info.mensaje_usuario, "codigo": info.codigo, "id_error": id_error},
    )


def mensaje_de(exc: HTTPException) -> str:
    """Mensaje amigable contenido en una HTTPException generada por auditar()."""
    if isinstance(exc.detail, dict):
        return exc.detail.get("mensaje") or "No se pudo completar la operación"
    return str(exc.detail)
