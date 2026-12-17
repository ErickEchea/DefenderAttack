"""Lógica del módulo compras (la usan la API y la web). Todo pasa por auditar()."""
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auditoria import ContextoAuditoria, auditar, fila_a_dict
from app.core.crud import Recurso
from app.core.errores import ErrorNegocio, NoEncontrado
from app.modulos.catalogo.modelos import Producto
from app.modulos.compras.esquemas import OrdenCompraCrear
from app.modulos.compras.modelos import DetalleOrdenCompra, OrdenCompra, Proveedor
from app.modulos.inventario.servicio import mover_stock

RECURSO_PROVEEDORES = Recurso(Proveedor, "compras", "proveedores", "proveedor", "proveedores",
                              ("ruc", "razon_social"))


def _requerir_usuario(ctx: ContextoAuditoria) -> int:
    if ctx.usuario_id is None:
        raise ErrorNegocio("Se requiere un usuario válido (inicie sesión o envíe X-Usuario)", 401, "USUARIO_REQUERIDO")
    return ctx.usuario_id


def _orden_o_404(db: Session, orden_id: int, bloquear: bool = False) -> OrdenCompra:
    consulta = select(OrdenCompra).where(OrdenCompra.id == orden_id)
    if bloquear:
        consulta = consulta.with_for_update(of=OrdenCompra)
    orden = db.scalar(consulta)
    if orden is None:
        raise NoEncontrado("orden de compra", orden_id)
    return orden


def _resumen(orden: OrdenCompra) -> dict:
    datos = fila_a_dict(orden)
    datos["detalles"] = [fila_a_dict(d) for d in orden.detalles]
    return datos


def crear_orden(db: Session, ctx: ContextoAuditoria, datos: OrdenCompraCrear) -> OrdenCompra:
    with auditar(db, ctx, accion="Crear orden de compra", modulo="compras", tabla="ordenes_compra",
                 operacion="INSERT", datos_entrada=datos) as op:
        orden = OrdenCompra(proveedor_id=datos.proveedor_id, bodega_id=datos.bodega_id,
                            usuario_id=_requerir_usuario(ctx), observacion=datos.observacion)
        db.add(orden)
        db.flush()   # si el proveedor o la bodega no existen, aquí falla la llave foránea
        op.registro_id = orden.id
        for linea in datos.detalles:
            producto = db.get(Producto, linea.producto_id)
            if producto is None:
                raise NoEncontrado("producto", linea.producto_id)
            db.add(DetalleOrdenCompra(orden_compra_id=orden.id, producto_id=producto.id, cantidad=linea.cantidad,
                                      costo_unitario=linea.costo_unitario, porcentaje_iva=producto.porcentaje_iva))
        db.flush()
        subtotal, impuesto = db.execute(
            select(func.sum(DetalleOrdenCompra.subtotal), func.sum(DetalleOrdenCompra.impuesto))
            .where(DetalleOrdenCompra.orden_compra_id == orden.id)
        ).one()
        orden.subtotal, orden.impuesto, orden.total = subtotal, impuesto, subtotal + impuesto
        db.flush()
        db.refresh(orden)
        op.datos_nuevos = _resumen(orden)
        op.accion_realizada = f"Creó orden de compra {orden.numero} por ${orden.total} ({len(orden.detalles)} ítems)"
    return orden


def listar_ordenes(db: Session, ctx: ContextoAuditoria, *, estado: str | None = None, limite: int = 50,
                   desplazamiento: int = 0) -> tuple[list[OrdenCompra], int]:
    with auditar(db, ctx, accion="Consultar órdenes de compra", modulo="compras", tabla="ordenes_compra",
                 operacion="SELECT",
                 datos_entrada={"estado": estado, "limite": limite, "desplazamiento": desplazamiento}) as op:
        consulta = select(OrdenCompra)
        if estado:
            consulta = consulta.where(OrdenCompra.estado == estado.upper())
        total = db.scalar(select(func.count()).select_from(consulta.subquery()))
        filas = db.scalars(consulta.order_by(OrdenCompra.id.desc()).limit(limite).offset(desplazamiento)).unique().all()
        op.accion_realizada = f"Consultó {len(filas)} de {total} órdenes de compra"
    return list(filas), total


def obtener_orden(db: Session, ctx: ContextoAuditoria, orden_id: int) -> OrdenCompra:
    with auditar(db, ctx, accion=f"Consultar orden de compra #{orden_id}", modulo="compras",
                 tabla="ordenes_compra", operacion="SELECT", registro_id=orden_id) as op:
        orden = _orden_o_404(db, orden_id)
        op.accion_realizada = f"Consultó orden de compra {orden.numero}"
    return orden


def recibir_orden(db: Session, ctx: ContextoAuditoria, orden_id: int) -> OrdenCompra:
    with auditar(db, ctx, accion=f"Recibir orden de compra #{orden_id}", modulo="compras",
                 tabla="ordenes_compra", operacion="UPDATE", registro_id=orden_id) as op:
        usuario_id = _requerir_usuario(ctx)
        orden = _orden_o_404(db, orden_id, bloquear=True)
        if orden.estado != "PENDIENTE":
            raise ErrorNegocio(f"La orden {orden.numero} está {orden.estado}; solo se reciben órdenes PENDIENTES",
                               409, "ESTADO_INVALIDO")
        op.datos_anteriores = {"estado": orden.estado, "fecha_recepcion": None}
        movimientos = []
        for linea in orden.detalles:
            mov = mover_stock(db, producto_id=linea.producto_id, bodega_id=orden.bodega_id, cantidad=linea.cantidad,
                              tipo="ENTRADA", referencia_tipo="ORDEN_COMPRA", referencia_id=orden.id,
                              observacion=f"Recepción {orden.numero}", usuario_id=usuario_id)
            movimientos.append({"producto_id": linea.producto_id, "stock_anterior": mov.stock_anterior,
                                "stock_resultante": mov.stock_resultante})
            # El último costo de compra actualiza el precio de compra del producto
            db.get(Producto, linea.producto_id).precio_compra = linea.costo_unitario
        orden.estado = "RECIBIDA"
        orden.fecha_recepcion = datetime.now(timezone.utc)
        db.flush()
        op.datos_nuevos = {"estado": orden.estado, "fecha_recepcion": orden.fecha_recepcion, "stock": movimientos}
        op.accion_realizada = f"Recibió orden de compra {orden.numero}: ingresaron {len(movimientos)} productos al stock"
    return orden


def anular_orden(db: Session, ctx: ContextoAuditoria, orden_id: int) -> OrdenCompra:
    with auditar(db, ctx, accion=f"Anular orden de compra #{orden_id}", modulo="compras",
                 tabla="ordenes_compra", operacion="UPDATE", registro_id=orden_id) as op:
        orden = _orden_o_404(db, orden_id, bloquear=True)
        if orden.estado != "PENDIENTE":
            raise ErrorNegocio(f"La orden {orden.numero} está {orden.estado}; solo se anulan órdenes PENDIENTES",
                               409, "ESTADO_INVALIDO")
        op.datos_anteriores = {"estado": orden.estado}
        orden.estado = "ANULADA"
        op.datos_nuevos = {"estado": orden.estado}
        op.accion_realizada = f"Anuló orden de compra {orden.numero}"
    return orden
