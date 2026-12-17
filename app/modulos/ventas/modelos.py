from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, Computed, DateTime, FetchedValue, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.cifrado import TextoCifrado
from app.database import Base
from app.modulos.catalogo.modelos import Producto
from app.modulos.inventario.modelos import Bodega
from app.modulos.seguridad.modelos import Usuario

ESQUEMA = {"schema": "ventas"}


class Cliente(Base):
    __tablename__ = "clientes"
    __table_args__ = ESQUEMA

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tipo_identificacion: Mapped[str] = mapped_column(String(10), server_default="CEDULA")
    identificacion: Mapped[str] = mapped_column(String(20))
    nombres: Mapped[str] = mapped_column(String(100))
    apellidos: Mapped[str | None] = mapped_column(String(100))
    # Datos personales: se guardan cifrados con AES-256-GCM (ver app/core/cifrado.py)
    correo: Mapped[str | None] = mapped_column(TextoCifrado)
    telefono: Mapped[str | None] = mapped_column(TextoCifrado)
    direccion: Mapped[str | None] = mapped_column(TextoCifrado)
    activo: Mapped[bool] = mapped_column(Boolean, server_default="true")
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Factura(Base):
    __tablename__ = "facturas"
    __table_args__ = ESQUEMA

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    numero: Mapped[str] = mapped_column(String(20), server_default=FetchedValue())
    cliente_id: Mapped[int] = mapped_column(ForeignKey("ventas.clientes.id"))
    usuario_id: Mapped[int] = mapped_column(ForeignKey("seguridad.usuarios.id"))
    bodega_id: Mapped[int] = mapped_column(ForeignKey("inventario.bodegas.id"))
    fecha_emision: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")
    impuesto: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")
    estado: Mapped[str] = mapped_column(String(10), server_default="EMITIDA")
    observacion: Mapped[str | None] = mapped_column(String(255))

    detalles: Mapped[list["DetalleFactura"]] = relationship(
        back_populates="factura", lazy="selectin", order_by="DetalleFactura.id"
    )
    pagos: Mapped[list["Pago"]] = relationship(back_populates="factura", lazy="selectin", order_by="Pago.id")
    cliente: Mapped[Cliente] = relationship(lazy="joined")
    bodega: Mapped[Bodega] = relationship(lazy="joined")
    usuario: Mapped[Usuario] = relationship(lazy="joined")


class DetalleFactura(Base):
    __tablename__ = "detalle_factura"
    __table_args__ = ESQUEMA

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    factura_id: Mapped[int] = mapped_column(ForeignKey("ventas.facturas.id"))
    producto_id: Mapped[int] = mapped_column(ForeignKey("catalogo.productos.id"))
    cantidad: Mapped[int] = mapped_column(Integer)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    descuento: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")
    porcentaje_iva: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), Computed("round(cantidad * precio_unitario - descuento, 2)"))
    impuesto: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), Computed("round((cantidad * precio_unitario - descuento) * porcentaje_iva / 100, 2)")
    )

    factura: Mapped[Factura] = relationship(back_populates="detalles")
    producto: Mapped[Producto] = relationship(lazy="joined")


class Pago(Base):
    __tablename__ = "pagos"
    __table_args__ = ESQUEMA

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    factura_id: Mapped[int] = mapped_column(ForeignKey("ventas.facturas.id"))
    metodo: Mapped[str] = mapped_column(String(15))
    monto: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    referencia: Mapped[str | None] = mapped_column(String(100))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("seguridad.usuarios.id"))
    fecha_pago: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    factura: Mapped[Factura] = relationship(back_populates="pagos")
    usuario: Mapped[Usuario | None] = relationship(lazy="joined")
