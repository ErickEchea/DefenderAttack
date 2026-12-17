"""Dashboard: indicadores y ventas de los últimos 7 días (consulta auditada)."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errores import mensaje_de
from app.database import obtener_db
from app.web.formularios import consultar
from app.web.plantillas import render
from app.web.sesion import UsuarioWeb, flash, usuario_actual

router = APIRouter(include_in_schema=False)

_SQL_INDICADORES = text("""
    SELECT
      (SELECT count(*) FROM catalogo.productos WHERE activo) AS productos,
      (SELECT count(*) FROM ventas.clientes WHERE activo) AS clientes,
      (SELECT coalesce(sum(total), 0) FROM ventas.facturas
        WHERE estado <> 'ANULADA' AND fecha_emision::date = current_date) AS ventas_hoy,
      (SELECT count(*) FROM ventas.facturas
        WHERE estado <> 'ANULADA' AND fecha_emision::date = current_date) AS facturas_hoy,
      (SELECT count(*) FROM (
          SELECT p.id FROM catalogo.productos p
          LEFT JOIN inventario.stock s ON s.producto_id = p.id
          WHERE p.activo GROUP BY p.id, p.stock_minimo
          HAVING coalesce(sum(s.cantidad), 0) <= p.stock_minimo) x) AS stock_bajo,
      (SELECT count(*) FROM auditoria.log_errores WHERE fecha_hora >= now() - interval '24 hours') AS errores_24h
""")

_SQL_VENTAS_7_DIAS = text("""
    SELECT d::date AS dia, coalesce(sum(f.total), 0) AS total, count(f.id) AS facturas
    FROM generate_series(current_date - 6, current_date, interval '1 day') AS d
    LEFT JOIN ventas.facturas f ON f.fecha_emision::date = d::date AND f.estado <> 'ANULADA'
    GROUP BY d ORDER BY d
""")

_SQL_STOCK_BAJO = text("""
    SELECT p.codigo, p.nombre, coalesce(sum(s.cantidad), 0)::int AS stock, p.stock_minimo
    FROM catalogo.productos p
    LEFT JOIN inventario.stock s ON s.producto_id = p.id
    WHERE p.activo
    GROUP BY p.id
    HAVING coalesce(sum(s.cantidad), 0) <= p.stock_minimo
    ORDER BY coalesce(sum(s.cantidad), 0) - p.stock_minimo, p.codigo
    LIMIT 6
""")

_SQL_ULTIMAS_FACTURAS = text("""
    SELECT f.id, f.numero, f.fecha_emision, f.total, f.estado,
           trim(c.nombres || ' ' || coalesce(c.apellidos, '')) AS cliente
    FROM ventas.facturas f JOIN ventas.clientes c ON c.id = f.cliente_id
    ORDER BY f.id DESC LIMIT 6
""")


def _datos(db: Session) -> dict:
    return {
        "indicadores": dict(db.execute(_SQL_INDICADORES).mappings().one()),
        "ventas": [dict(f) for f in db.execute(_SQL_VENTAS_7_DIAS).mappings()],
        "stock_bajo": [dict(f) for f in db.execute(_SQL_STOCK_BAJO).mappings()],
        "ultimas_facturas": [dict(f) for f in db.execute(_SQL_ULTIMAS_FACTURAS).mappings()],
    }


@router.get("/")
def dashboard(request: Request, db: Session = Depends(obtener_db), usuario: UsuarioWeb = Depends(usuario_actual)):
    datos: dict = {"indicadores": {}, "ventas": [], "stock_bajo": [], "ultimas_facturas": []}
    try:
        datos = consultar(db, usuario.ctx, accion="Consultar dashboard", modulo="sistema", tabla=None,
                          funcion=lambda: _datos(db), descripcion=lambda d: "Consultó el dashboard")
    except HTTPException as exc:
        flash(request, mensaje_de(exc), "danger")
    grafico = {
        "etiquetas": [v["dia"].strftime("%d/%m") for v in datos["ventas"]],
        "totales": [float(v["total"]) for v in datos["ventas"]],
        "facturas": [v["facturas"] for v in datos["ventas"]],
    }
    return render(request, "dashboard.html", {**datos, "grafico": grafico})
