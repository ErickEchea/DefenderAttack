"""Lógica del módulo ventas (la usan la API y la web). Todo pasa por auditar()."""
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.auditoria import ContextoAuditoria, auditar, fila_a_dict
from app.core.crud import Recurso
from app.core.errores import ErrorNegocio, NoEncontrado
from app.modulos.catalogo.modelos import Producto
from app.modulos.inventario.servicio import mover_stock
from app.modulos.ventas.esquemas import FacturaCrear, PagoCrear
from app.modulos.ventas.modelos import Cliente, DetalleFactura, Factura, Pago

RECURSO_CLIENTES = Recurso(Cliente, "ventas", "clientes", "cliente", "clientes",
                           ("identificacion", "nombres", "apellidos"))


def _factura_o_404(db: Session, factura_id: int, bloquear: bool = False) -> Factura:
    consulta = select(Factura).where(Factura.id == factura_id)
    if bloquear:
        consulta = consulta.with_for_update(of=Factura)
    factura = db.scalar(consulta)
    if factura is None:
        raise NoEncontrado("factura", factura_id)
    return factura


def _resumen(factura: Factura) -> dict:
    datos = fila_a_dict(factura)
    datos["detalles"] = [fila_a_dict(d) for d in factura.detalles]
    return datos


def saldo_factura(factura: Factura) -> Decimal:
    return factura.total - sum((p.monto for p in factura.pagos), Decimal("0"))


def crear_factura(db: Session, ctx: ContextoAuditoria, datos: FacturaCrear) -> Factura:
    """Cabecera + detalle + salida de stock + kardex + bitácora: todo o nada."""
    with auditar(db, ctx, accion="Crear factura", modulo="ventas", tabla="facturas", operacion="INSERT",
                 datos_entrada=datos) as op:
        if ctx.usuario_id is None:
            raise ErrorNegocio("Se requiere un usuario válido (inicie sesión o envíe X-Usuario)", 401,
                               "USUARIO_REQUERIDO")
        factura = Factura(cliente_id=datos.cliente_id, bodega_id=datos.bodega_id, usuario_id=ctx.usuario_id,
                          observacion=datos.observacion)
        db.add(factura)
        db.flush()   # si el cliente o la bodega no existen, aquí falla la llave foránea (23503)
        op.registro_id = factura.id

        stock_afectado = []
        for linea in datos.detalles:
            producto = db.get(Producto, linea.producto_id)
            if producto is None or not producto.activo:
                raise NoEncontrado("producto activo", linea.producto_id)
            db.add(DetalleFactura(factura_id=factura.id, producto_id=producto.id, cantidad=linea.cantidad,
                                  precio_unitario=producto.precio_venta, descuento=linea.descuento,
                                  porcentaje_iva=producto.porcentaje_iva))
            mov = mover_stock(db, producto_id=producto.id, bodega_id=factura.bodega_id, cantidad=-linea.cantidad,
                              tipo="SALIDA", referencia_tipo="FACTURA", referencia_id=factura.id,
                              observacion=f"Venta {factura.numero}", usuario_id=ctx.usuario_id)
            stock_afectado.append({"producto_id": producto.id, "stock_anterior": mov.stock_anterior,
                                   "stock_resultante": mov.stock_resultante})

        db.flush()
        subtotal, impuesto = db.execute(
            select(func.sum(DetalleFactura.subtotal), func.sum(DetalleFactura.impuesto))
            .where(DetalleFactura.factura_id == factura.id)
        ).one()
        factura.subtotal, factura.impuesto, factura.total = subtotal, impuesto, subtotal + impuesto
        db.flush()
        db.refresh(factura)

        op.datos_nuevos = {**_resumen(factura), "stock": stock_afectado}
        op.accion_realizada = (f"Creó factura {factura.numero} por ${factura.total} "
                               f"({len(factura.detalles)} ítems) al cliente #{factura.cliente_id}")
    return factura


def listar_facturas(db: Session, ctx: ContextoAuditoria, *, cliente_id: int | None = None,
                    estado: str | None = None, buscar: str | None = None, limite: int = 50,
                    desplazamiento: int = 0) -> tuple[list[Factura], int]:
    filtros = {"cliente_id": cliente_id, "estado": estado, "buscar": buscar, "limite": limite,
               "desplazamiento": desplazamiento}
    with auditar(db, ctx, accion="Consultar facturas", modulo="ventas", tabla="facturas", operacion="SELECT",
                 datos_entrada=filtros) as op:
        consulta = select(Factura).join(Cliente, Cliente.id == Factura.cliente_id)
        if cliente_id is not None:
            consulta = consulta.where(Factura.cliente_id == cliente_id)
        if estado:
            consulta = consulta.where(Factura.estado == estado.upper())
        if buscar:
            patron = f"%{buscar}%"
            consulta = consulta.where(or_(Factura.numero.ilike(patron), Cliente.nombres.ilike(patron),
                                          Cliente.apellidos.ilike(patron), Cliente.identificacion.ilike(patron)))
        total = db.scalar(select(func.count()).select_from(consulta.subquery()))
        filas = db.scalars(consulta.order_by(Factura.id.desc()).limit(limite).offset(desplazamiento)).unique().all()
        op.accion_realizada = f"Consultó {len(filas)} de {total} facturas"
    return list(filas), total


def obtener_factura(db: Session, ctx: ContextoAuditoria, factura_id: int) -> Factura:
    with auditar(db, ctx, accion=f"Consultar factura #{factura_id}", modulo="ventas", tabla="facturas",
                 operacion="SELECT", registro_id=factura_id) as op:
        factura = _factura_o_404(db, factura_id)
        op.accion_realizada = f"Consultó factura {factura.numero}"
    return factura


def anular_factura(db: Session, ctx: ContextoAuditoria, factura_id: int) -> Factura:
    with auditar(db, ctx, accion=f"Anular factura #{factura_id}", modulo="ventas", tabla="facturas",
                 operacion="UPDATE", registro_id=factura_id) as op:
        factura = _factura_o_404(db, factura_id, bloquear=True)
        if factura.estado == "ANULADA":
            raise ErrorNegocio(f"La factura {factura.numero} ya está anulada", 409, "ESTADO_INVALIDO")
        if factura.pagos:
            raise ErrorNegocio(f"La factura {factura.numero} tiene pagos registrados; no se puede anular",
                               409, "FACTURA_CON_PAGOS")
        op.datos_anteriores = {"estado": factura.estado}
        for linea in factura.detalles:
            mover_stock(db, producto_id=linea.producto_id, bodega_id=factura.bodega_id, cantidad=linea.cantidad,
                        tipo="ENTRADA", referencia_tipo="ANULACION_FACTURA", referencia_id=factura.id,
                        observacion=f"Anulación {factura.numero}", usuario_id=ctx.usuario_id)
        factura.estado = "ANULADA"
        op.datos_nuevos = {"estado": factura.estado}
        op.accion_realizada = f"Anuló factura {factura.numero} y devolvió {len(factura.detalles)} productos al stock"
    return factura


def registrar_pago(db: Session, ctx: ContextoAuditoria, factura_id: int, datos: PagoCrear) -> Pago:
    with auditar(db, ctx, accion=f"Registrar pago en factura #{factura_id}", modulo="ventas", tabla="pagos",
                 operacion="INSERT", datos_entrada=datos) as op:
        factura = _factura_o_404(db, factura_id, bloquear=True)
        if factura.estado == "ANULADA":
            raise ErrorNegocio(f"La factura {factura.numero} está anulada", 409, "ESTADO_INVALIDO")
        pagado = sum((p.monto for p in factura.pagos), Decimal("0"))
        saldo = factura.total - pagado
        if datos.monto > saldo:
            raise ErrorNegocio(f"El pago (${datos.monto}) supera el saldo pendiente (${saldo}) de {factura.numero}",
                               409, "PAGO_EXCEDE_SALDO")
        pago = Pago(factura_id=factura.id, metodo=datos.metodo, monto=datos.monto, referencia=datos.referencia,
                    usuario_id=ctx.usuario_id)
        db.add(pago)
        db.flush()   # un monto <= 0 lo rechaza el CHECK ck_pagos_monto
        db.refresh(pago)
        if pagado + datos.monto == factura.total:
            factura.estado = "PAGADA"
        op.registro_id = pago.id
        op.datos_nuevos = {**fila_a_dict(pago), "estado_factura": factura.estado, "saldo": saldo - datos.monto}
        op.accion_realizada = f"Registró pago de ${pago.monto} ({pago.metodo}) en factura {factura.numero}"
    return pago


def listar_pagos(db: Session, ctx: ContextoAuditoria, *, factura_id: int | None = None,
                 limite: int = 100) -> list[Pago]:
    with auditar(db, ctx, accion="Consultar pagos", modulo="ventas", tabla="pagos", operacion="SELECT",
                 datos_entrada={"factura_id": factura_id, "limite": limite}) as op:
        consulta = select(Pago).order_by(Pago.id.desc()).limit(limite)
        if factura_id is not None:
            consulta = consulta.where(Pago.factura_id == factura_id)
        filas = db.scalars(consulta).unique().all()
        op.accion_realizada = f"Consultó {len(filas)} pagos"
    return list(filas)
