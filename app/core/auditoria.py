"""Mecanismo central de auditoría (try / except).

Uso en cualquier endpoint:

    with auditar(db, ctx, accion="Crear cliente", modulo="ventas",
                 tabla="clientes", operacion="INSERT", datos_entrada=datos) as op:
        ...operación de negocio...
        op.registro_id = cliente.id
        op.accion_realizada = f"Creó cliente #{cliente.id}"

- try:    si el bloque termina bien se inserta la fila en auditoria.log_movimientos
          DENTRO de la misma transacción y se hace COMMIT (negocio + bitácora juntos).
- except: se hace ROLLBACK de la operación de negocio y, con otra conexión
          (engine_auditoria) y en otra transacción, se inserta en auditoria.log_errores,
          así el error queda guardado aunque lo demás se deshaga. Luego se lanza un
          HTTPException coherente (409, 422, 404, 500...).
"""
import ipaddress
import json
import time
import traceback
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from datetime import time as dtime
from decimal import Decimal
from typing import Any

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy import inspect as sa_inspect
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import config
from app.core.cifrado import TextoCifrado, cifrar
from app.core.errores import a_http, analizar_excepcion
from app.database import engine_auditoria, obtener_db

OPERACIONES = {"INSERT", "UPDATE", "DELETE", "SELECT", "LOGIN", "LOGOUT"}
CLAVES_SENSIBLES = ("contrasena", "password", "clave", "token", "secret")
MASCARA = "********"


# --------------------------------------------------------------------------- contexto
@dataclass
class ContextoAuditoria:
    """Quién, desde dónde y por qué endpoint se hace la operación."""
    usuario: str = "anonimo"
    usuario_id: int | None = None
    ip_origen: str | None = None
    user_agent: str | None = None
    endpoint: str | None = None
    metodo_http: str | None = None
    id_solicitud: str | None = None


@dataclass
class Operacion:
    """Datos que el bloque de negocio completa para la bitácora."""
    accion_realizada: str
    registro_id: Any = None
    datos_anteriores: Any = None
    datos_nuevos: Any = None
    usuario: str | None = None      # permite fijar el usuario (p. ej. en el login)
    usuario_id: int | None = None


def _ip_valida(valor: str | None) -> str | None:
    if not valor:
        return None
    valor = valor.strip()
    try:
        return str(ipaddress.ip_address(valor))
    except ValueError:
        return None


def obtener_ip(request: Request) -> str | None:
    """IP real del cliente: primera IP de X-Forwarded-For o, si no existe, la del socket."""
    reenviada = request.headers.get("x-forwarded-for")
    if reenviada:
        ip = _ip_valida(reenviada.split(",")[0])
        if ip:
            return ip
    return _ip_valida(request.client.host if request.client else None)


def construir_contexto(request: Request, db: Session, *, token: str | None = None,
                       permitir_x_usuario: bool | None = None) -> ContextoAuditoria:
    """Arma el contexto de auditoría del request.

    token: sesión a validar. La API lo toma del header Authorization: Bearer;
           la web lo pasa explícitamente desde su cookie de sesión firmada.
    permitir_x_usuario: la web lo desactiva (solo confía en su sesión).
    """
    usuario, usuario_id = "anonimo", None
    if permitir_x_usuario is None:
        permitir_x_usuario = config.permitir_x_usuario

    # 1) Usuario autenticado por token (login)
    if token is None:
        autorizacion = request.headers.get("authorization", "")
        if autorizacion.lower().startswith("bearer "):
            token = autorizacion[7:].strip()
    if token:
        fila = db.execute(
            text("""
                SELECT u.id, u.nombre_usuario
                FROM seguridad.sesiones s
                JOIN seguridad.usuarios u ON u.id = s.usuario_id
                WHERE s.token = :token AND s.cerrada_en IS NULL
                  AND s.expira_en > now() AND u.activo
            """),
            {"token": token},
        ).first()
        if fila:
            usuario_id, usuario = fila.id, fila.nombre_usuario

    # 2) Para pruebas: header X-Usuario
    if usuario_id is None and permitir_x_usuario:
        cabecera = (request.headers.get("x-usuario") or "").strip()[:100]
        if cabecera:
            usuario = cabecera
            usuario_id = db.execute(
                text("SELECT id FROM seguridad.usuarios WHERE nombre_usuario = :u AND activo"),
                {"u": cabecera},
            ).scalar()

    return ContextoAuditoria(
        usuario=usuario,
        usuario_id=usuario_id,
        ip_origen=obtener_ip(request),
        user_agent=(request.headers.get("user-agent") or "")[:500] or None,
        endpoint=request.url.path[:255],
        metodo_http=request.method,
        id_solicitud=getattr(request.state, "id_solicitud", None),
    )


_esquema_bearer = HTTPBearer(auto_error=False, description="Token obtenido en /api/seguridad/login")


def obtener_contexto(
    request: Request,
    db: Session = Depends(obtener_db),
    _token: HTTPAuthorizationCredentials | None = Depends(_esquema_bearer),
    _x_usuario: str | None = Header(None, alias="X-Usuario", description="Solo pruebas: usuario que opera"),
) -> ContextoAuditoria:
    """Dependencia de FastAPI. Los parámetros _token y _x_usuario solo documentan Swagger;
    la lectura real de los headers se hace en construir_contexto()."""
    return construir_contexto(request, db)


# --------------------------------------------------------------------------- utilidades JSON
def sanitizar(valor: Any) -> Any:
    """Convierte a tipos JSON y enmascara contraseñas/tokens."""
    if isinstance(valor, BaseModel):
        valor = valor.model_dump()
    if isinstance(valor, dict):
        return {
            str(k): (MASCARA if any(s in str(k).lower() for s in CLAVES_SENSIBLES) else sanitizar(v))
            for k, v in valor.items()
        }
    if isinstance(valor, (list, tuple, set)):
        return [sanitizar(v) for v in valor]
    return valor


def _por_defecto(valor: Any) -> Any:
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, (datetime, date, dtime)):
        return valor.isoformat()
    return str(valor)


def a_json(valor: Any) -> str | None:
    if valor is None:
        return None
    return json.dumps(sanitizar(valor), default=_por_defecto, ensure_ascii=False)


def fila_a_dict(objeto: Any) -> dict:
    """Instantánea de las columnas de un objeto ORM (para datos_anteriores/nuevos).
    Las columnas cifradas se guardan cifradas también en la bitácora."""
    return {
        attr.key: cifrar(getattr(objeto, attr.key)) if isinstance(attr.columns[0].type, TextoCifrado)
        else getattr(objeto, attr.key)
        for attr in sa_inspect(objeto).mapper.column_attrs
    }


# --------------------------------------------------------------------------- escritura de bitácoras
_SQL_MOVIMIENTO = text("""
    INSERT INTO auditoria.log_movimientos (
        usuario, usuario_id, accion_realizada, modulo, tabla_afectada, operacion,
        registro_id, datos_anteriores, datos_nuevos, ip_origen, user_agent,
        endpoint, metodo_http, resultado, origen, id_solicitud, duracion_ms)
    VALUES (
        :usuario, :usuario_id, :accion, :modulo, :tabla, :operacion,
        :registro_id, CAST(:anteriores AS jsonb), CAST(:nuevos AS jsonb), CAST(:ip AS inet), :user_agent,
        :endpoint, :metodo, 'EXITO', 'APP', CAST(:id_solicitud AS uuid), :duracion)
""")

_SQL_ERROR = text("""
    INSERT INTO auditoria.log_errores (
        usuario, usuario_id, accion_intentada, modulo, tabla_afectada, operacion,
        registro_id, mensaje_error, detalle_error, codigo_error, codigo_http, tipo_excepcion,
        traza_error, datos_entrada, ip_origen, user_agent, endpoint, metodo_http,
        id_solicitud, duracion_ms)
    VALUES (
        :usuario, :usuario_id, :accion, :modulo, :tabla, :operacion,
        :registro_id, :mensaje, :detalle, :codigo, :codigo_http, :tipo,
        :traza, CAST(:datos AS jsonb), CAST(:ip AS inet), :user_agent, :endpoint, :metodo,
        CAST(:id_solicitud AS uuid), :duracion)
    RETURNING id
""")


def _texto(valor: Any) -> str | None:
    return None if valor is None else str(valor)


def _marcar_transaccion_app(db: Session, ctx: ContextoAuditoria) -> None:
    """Variables locales a la transacción: los triggers ven origen=APP y no duplican."""
    db.execute(
        text("""SELECT set_config('tiendasys.origen', 'APP', true),
                       set_config('tiendasys.usuario', :usuario, true),
                       set_config('tiendasys.usuario_id', :usuario_id, true)"""),
        {"usuario": ctx.usuario, "usuario_id": _texto(ctx.usuario_id) or ""},
    )


def registrar_error(
    ctx: ContextoAuditoria,
    *,
    accion: str,
    modulo: str,
    tabla: str | None,
    operacion: str,
    exc: BaseException,
    datos_entrada: Any = None,
    registro_id: Any = None,
    usuario: str | None = None,
    usuario_id: int | None = None,
    duracion_ms: int | None = None,
) -> int | None:
    """Inserta en auditoria.log_errores en una conexión y transacción independientes.

    Nunca lanza excepciones: si la bitácora falla, se informa por consola y la
    respuesta al cliente sigue su curso normal.
    """
    info = analizar_excepcion(exc)
    traza = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    try:
        with engine_auditoria.begin() as conexion:   # BEGIN ... COMMIT propio
            return conexion.execute(_SQL_ERROR, {
                "usuario": usuario or ctx.usuario,
                "usuario_id": usuario_id if usuario_id is not None else ctx.usuario_id,
                "accion": accion,
                "modulo": modulo,
                "tabla": tabla,
                "operacion": operacion if operacion in OPERACIONES else "SELECT",
                "registro_id": _texto(registro_id),
                "mensaje": info.mensaje,
                "detalle": info.detalle,
                "codigo": info.codigo,
                "codigo_http": info.status,
                "tipo": info.tipo[:150],
                "traza": traza,
                "datos": a_json(datos_entrada),
                "ip": ctx.ip_origen,
                "user_agent": ctx.user_agent,
                "endpoint": ctx.endpoint,
                "metodo": ctx.metodo_http,
                "id_solicitud": ctx.id_solicitud,
                "duracion": duracion_ms,
            }).scalar_one()
    except Exception as fallo:  # la auditoría jamás debe tumbar la respuesta
        print(f"[AUDITORIA] No se pudo registrar el error en log_errores: {fallo!r}")
        return None


@contextmanager
def auditar(
    db: Session,
    ctx: ContextoAuditoria,
    *,
    accion: str,
    modulo: str,
    tabla: str | None,
    operacion: str,
    datos_entrada: Any = None,
    registro_id: Any = None,
) -> Iterator[Operacion]:
    """Context manager try/except que audita cualquier operación del sistema."""
    op = Operacion(accion_realizada=accion, registro_id=registro_id)
    inicio = time.perf_counter()
    try:
        _marcar_transaccion_app(db, ctx)
        yield op                       # <- aquí se ejecuta la operación de negocio
        db.flush()
        db.execute(_SQL_MOVIMIENTO, {
            "usuario": op.usuario or ctx.usuario,
            "usuario_id": op.usuario_id if op.usuario_id is not None else ctx.usuario_id,
            "accion": op.accion_realizada,
            "modulo": modulo,
            "tabla": tabla,
            "operacion": operacion,
            "registro_id": _texto(op.registro_id),
            "anteriores": a_json(op.datos_anteriores),
            "nuevos": a_json(op.datos_nuevos),
            "ip": ctx.ip_origen,
            "user_agent": ctx.user_agent,
            "endpoint": ctx.endpoint,
            "metodo": ctx.metodo_http,
            "id_solicitud": ctx.id_solicitud,
            "duracion": int((time.perf_counter() - inicio) * 1000),
        })
        db.commit()                    # negocio + log_movimientos en una sola transacción
    except Exception as exc:
        db.rollback()                  # se deshace TODO lo de la operación de negocio
        id_error = registrar_error(
            ctx,
            accion=accion,
            modulo=modulo,
            tabla=tabla,
            operacion=operacion,
            exc=exc,
            datos_entrada=datos_entrada,
            registro_id=op.registro_id,
            usuario=op.usuario,
            usuario_id=op.usuario_id,
            duracion_ms=int((time.perf_counter() - inicio) * 1000),
        )
        raise a_http(analizar_excepcion(exc), id_error) from exc
