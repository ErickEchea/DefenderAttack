"""Consulta de las bitácoras de auditoría. Consultar la auditoría también queda auditado."""
from dataclasses import asdict, dataclass
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import ContextoAuditoria, auditar
from app.core.errores import NoEncontrado

COLUMNAS_MOVIMIENTOS = (
    "id, usuario, usuario_id, fecha, hora, fecha_hora, accion_realizada, modulo, tabla_afectada, operacion, "
    "registro_id, datos_anteriores, datos_nuevos, host(ip_origen) AS ip_origen, user_agent, endpoint, metodo_http, "
    "resultado, origen, id_solicitud, duracion_ms"
)
COLUMNAS_ERRORES = (
    "id, usuario, usuario_id, fecha, hora, fecha_hora, accion_intentada, modulo, tabla_afectada, operacion, "
    "registro_id, mensaje_error, detalle_error, codigo_error, codigo_http, tipo_excepcion, datos_entrada, "
    "host(ip_origen) AS ip_origen, user_agent, endpoint, metodo_http, resultado, id_solicitud, duracion_ms"
)
OPERACIONES = ("INSERT", "UPDATE", "DELETE", "SELECT", "LOGIN", "LOGOUT")
MODULOS = ("seguridad", "catalogo", "inventario", "compras", "ventas", "auditoria", "sistema")


@dataclass
class FiltrosAuditoria:
    usuario: str | None = None
    modulo: str | None = None
    operacion: str | None = None
    origen: str | None = None          # solo log_movimientos: APP / TRIGGER
    codigo_error: str | None = None    # solo log_errores
    desde: date | None = None
    hasta: date | None = None

    def activos(self) -> dict:
        return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in asdict(self).items() if v}


def _where(tabla: str, f: FiltrosAuditoria) -> tuple[str, dict]:
    condiciones, parametros = [], {}
    if f.usuario:
        condiciones.append("usuario ILIKE :usuario")
        parametros["usuario"] = f"%{f.usuario}%"
    if f.modulo:
        condiciones.append("modulo = :modulo")
        parametros["modulo"] = f.modulo
    if f.operacion:
        condiciones.append("operacion = :operacion")
        parametros["operacion"] = f.operacion.upper()
    if f.origen and tabla == "log_movimientos":
        condiciones.append("origen = :origen")
        parametros["origen"] = f.origen.upper()
    if f.codigo_error and tabla == "log_errores":
        condiciones.append("codigo_error = :codigo_error")
        parametros["codigo_error"] = f.codigo_error
    if f.desde:
        condiciones.append("fecha >= :desde")
        parametros["desde"] = f.desde
    if f.hasta:
        condiciones.append("fecha <= :hasta")
        parametros["hasta"] = f.hasta
    return (f"WHERE {' AND '.join(condiciones)}" if condiciones else ""), parametros


def _consultar(db: Session, tabla: str, columnas: str, f: FiltrosAuditoria, limite: int,
               desplazamiento: int) -> tuple[list[dict], int]:
    donde, parametros = _where(tabla, f)
    total = db.execute(text(f"SELECT count(*) FROM auditoria.{tabla} {donde}"), parametros).scalar()
    filas = db.execute(
        text(f"SELECT {columnas} FROM auditoria.{tabla} {donde} ORDER BY id DESC LIMIT :limite OFFSET :desp"),
        {**parametros, "limite": limite, "desp": desplazamiento},
    ).mappings().all()
    return [dict(f) for f in filas], total


def listar_movimientos(db: Session, ctx: ContextoAuditoria, filtros: FiltrosAuditoria, *, limite: int = 20,
                       desplazamiento: int = 0, exportar: bool = False) -> tuple[list[dict], int]:
    accion = "Exportar log de movimientos a CSV" if exportar else "Consultar log de movimientos"
    with auditar(db, ctx, accion=accion, modulo="auditoria", tabla="log_movimientos", operacion="SELECT",
                 datos_entrada={**filtros.activos(), "limite": limite, "desplazamiento": desplazamiento}) as op:
        filas, total = _consultar(db, "log_movimientos", COLUMNAS_MOVIMIENTOS, filtros, limite, desplazamiento)
        op.accion_realizada = (f"Exportó {len(filas)} registros de log_movimientos a CSV" if exportar
                               else f"Consultó {len(filas)} de {total} registros de log_movimientos")
    return filas, total


def listar_errores(db: Session, ctx: ContextoAuditoria, filtros: FiltrosAuditoria, *, limite: int = 20,
                   desplazamiento: int = 0, exportar: bool = False) -> tuple[list[dict], int]:
    accion = "Exportar log de errores a CSV" if exportar else "Consultar log de errores"
    with auditar(db, ctx, accion=accion, modulo="auditoria", tabla="log_errores", operacion="SELECT",
                 datos_entrada={**filtros.activos(), "limite": limite, "desplazamiento": desplazamiento}) as op:
        filas, total = _consultar(db, "log_errores", COLUMNAS_ERRORES, filtros, limite, desplazamiento)
        op.accion_realizada = (f"Exportó {len(filas)} registros de log_errores a CSV" if exportar
                               else f"Consultó {len(filas)} de {total} registros de log_errores")
    return filas, total


def obtener_registro(db: Session, ctx: ContextoAuditoria, tabla: str, registro_id: int) -> dict:
    """Detalle completo (incluida la traza en log_errores) de un registro de auditoría."""
    columnas = COLUMNAS_ERRORES + ", traza_error" if tabla == "log_errores" else COLUMNAS_MOVIMIENTOS
    with auditar(db, ctx, accion=f"Consultar detalle de {tabla} #{registro_id}", modulo="auditoria", tabla=tabla,
                 operacion="SELECT", registro_id=registro_id) as op:
        fila = db.execute(text(f"SELECT {columnas} FROM auditoria.{tabla} WHERE id = :id"),
                          {"id": registro_id}).mappings().first()
        if fila is None:
            raise NoEncontrado(f"registro de {tabla}", registro_id)
        op.accion_realizada = f"Consultó el detalle de {tabla} #{registro_id}"
    return dict(fila)


def resumen(db: Session, ctx: ContextoAuditoria) -> dict:
    with auditar(db, ctx, accion="Consultar resumen de auditoría", modulo="auditoria", tabla="log_movimientos",
                 operacion="SELECT") as op:
        consulta = """
            SELECT {campo}, sum(exitos)::int AS exitos, sum(errores)::int AS errores
            FROM (SELECT {campo}, 1 AS exitos, 0 AS errores FROM auditoria.log_movimientos
                  UNION ALL
                  SELECT {campo}, 0, 1 FROM auditoria.log_errores) t
            GROUP BY {campo} ORDER BY {campo}
        """
        por_usuario = db.execute(text(consulta.format(campo="usuario"))).mappings().all()
        por_modulo = db.execute(text(consulta.format(campo="modulo"))).mappings().all()
        op.accion_realizada = "Consultó el resumen de auditoría"
    return {"por_usuario": [dict(f) for f in por_usuario], "por_modulo": [dict(f) for f in por_modulo]}
