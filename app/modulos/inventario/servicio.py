"""Lógica de inventario: la usan ventas, compras, los ajustes manuales, la API y la web."""
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.auditoria import ContextoAuditoria, auditar, fila_a_dict
from app.core.crud import Recurso
from app.core.errores import ErrorNegocio
from app.modulos.catalogo.modelos import Producto
from app.modulos.inventario.esquemas import AjusteCrear
from app.modulos.inventario.modelos import Bodega, MovimientoInventario, Stock

RECURSO_BODEGAS = Recurso(Bodega, "inventario", "bodegas", "bodega", "bodegas", ("codigo", "nombre"))


def mover_stock(
    db: Session,
    *,
    producto_id: int,
    bodega_id: int,
    cantidad: int,
    tipo: str,
    referencia_tipo: str,
    referencia_id: int | None,
    observacion: str | None,
    usuario_id: int | None,
) -> MovimientoInventario:
    """Suma (cantidad > 0) o resta (cantidad < 0) stock y registra el movimiento de kardex.

    Bloquea la fila de stock (SELECT ... FOR UPDATE) para evitar ventas simultáneas
    del mismo producto. No hace commit: se ejecuta dentro de la transacción del llamador.
    """
    stock = db.scalar(
        select(Stock).where(Stock.producto_id == producto_id, Stock.bodega_id == bodega_id).with_for_update(of=Stock)
    )
    disponible = stock.cantidad if stock else 0
    resultante = disponible + cantidad
    if resultante < 0:
        producto = db.get(Producto, producto_id)
        bodega = db.get(Bodega, bodega_id)
        nombre = f"{producto.codigo} - {producto.nombre}" if producto else f"#{producto_id}"
        donde = bodega.nombre if bodega else f"la bodega #{bodega_id}"
        raise ErrorNegocio(
            f"No hay stock suficiente para el producto {nombre} en {donde}: disponible {disponible}, "
            f"solicitado {-cantidad}",
            409,
            "STOCK_INSUFICIENTE",
        )
    if stock is None:
        stock = Stock(producto_id=producto_id, bodega_id=bodega_id, cantidad=0)
        db.add(stock)
    stock.cantidad = resultante

    movimiento = MovimientoInventario(
        producto_id=producto_id,
        bodega_id=bodega_id,
        tipo=tipo,
        cantidad=abs(cantidad),
        stock_anterior=disponible,
        stock_resultante=resultante,
        referencia_tipo=referencia_tipo,
        referencia_id=referencia_id,
        observacion=observacion,
        usuario_id=usuario_id,
    )
    db.add(movimiento)
    db.flush()
    return movimiento


def listar_stock(db: Session, ctx: ContextoAuditoria, *, producto_id: int | None = None,
                 bodega_id: int | None = None, buscar: str | None = None, solo_bajo: bool = False,
                 limite: int = 500, desplazamiento: int = 0) -> tuple[list[Stock], int]:
    filtros = {"producto_id": producto_id, "bodega_id": bodega_id, "buscar": buscar, "solo_bajo": solo_bajo,
               "limite": limite, "desplazamiento": desplazamiento}
    with auditar(db, ctx, accion="Consultar stock", modulo="inventario", tabla="stock", operacion="SELECT",
                 datos_entrada=filtros) as op:
        consulta = select(Stock).join(Producto, Producto.id == Stock.producto_id)
        if producto_id is not None:
            consulta = consulta.where(Stock.producto_id == producto_id)
        if bodega_id is not None:
            consulta = consulta.where(Stock.bodega_id == bodega_id)
        if buscar:
            consulta = consulta.where(or_(Producto.codigo.ilike(f"%{buscar}%"), Producto.nombre.ilike(f"%{buscar}%")))
        if solo_bajo:
            consulta = consulta.where(Stock.cantidad <= Producto.stock_minimo)
        total = db.scalar(select(func.count()).select_from(consulta.subquery()))
        filas = db.scalars(consulta.order_by(Stock.bodega_id, Producto.codigo).limit(limite)
                           .offset(desplazamiento)).unique().all()
        op.accion_realizada = f"Consultó stock ({len(filas)} de {total} registros)"
    return list(filas), total


def ajustar_stock(db: Session, ctx: ContextoAuditoria, datos: AjusteCrear) -> MovimientoInventario:
    with auditar(db, ctx, accion="Ajustar stock", modulo="inventario", tabla="stock", operacion="UPDATE",
                 datos_entrada=datos) as op:
        movimiento = mover_stock(
            db, producto_id=datos.producto_id, bodega_id=datos.bodega_id, cantidad=datos.cantidad,
            tipo="AJUSTE_POSITIVO" if datos.cantidad > 0 else "AJUSTE_NEGATIVO", referencia_tipo="AJUSTE",
            referencia_id=None, observacion=datos.observacion, usuario_id=ctx.usuario_id,
        )
        db.refresh(movimiento)
        op.registro_id = movimiento.id
        op.datos_anteriores = {"producto_id": datos.producto_id, "bodega_id": datos.bodega_id,
                               "cantidad": movimiento.stock_anterior}
        op.datos_nuevos = fila_a_dict(movimiento)
        op.accion_realizada = (f"Ajustó stock del producto #{datos.producto_id} en bodega #{datos.bodega_id}: "
                               f"{movimiento.stock_anterior} -> {movimiento.stock_resultante}")
    return movimiento


def listar_movimientos(db: Session, ctx: ContextoAuditoria, *, producto_id: int | None = None,
                       bodega_id: int | None = None, tipo: str | None = None, limite: int = 100,
                       desplazamiento: int = 0) -> tuple[list[MovimientoInventario], int]:
    filtros = {"producto_id": producto_id, "bodega_id": bodega_id, "tipo": tipo, "limite": limite,
               "desplazamiento": desplazamiento}
    with auditar(db, ctx, accion="Consultar movimientos de inventario", modulo="inventario",
                 tabla="movimientos_inventario", operacion="SELECT", datos_entrada=filtros) as op:
        consulta = select(MovimientoInventario)
        if producto_id is not None:
            consulta = consulta.where(MovimientoInventario.producto_id == producto_id)
        if bodega_id is not None:
            consulta = consulta.where(MovimientoInventario.bodega_id == bodega_id)
        if tipo:
            consulta = consulta.where(MovimientoInventario.tipo == tipo)
        total = db.scalar(select(func.count()).select_from(consulta.subquery()))
        filas = db.scalars(consulta.order_by(MovimientoInventario.id.desc()).limit(limite)
                           .offset(desplazamiento)).unique().all()
        op.accion_realizada = f"Consultó {len(filas)} de {total} movimientos de inventario"
    return list(filas), total
