from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, Computed, DateTime, FetchedValue, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.cifrado import TextoCifrado
from app.database import Base
from app.modulos.catalogo.modelos import Producto
from app.modulos.inventario.modelos import Bodega
from app.modulos.seguridad.modelos import Usuario

ESQUEMA = {"schema": "compras"}


class Proveedor(Base):
    __tablename__ = "proveedores"
    __table_args__ = ESQUEMA

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ruc: Mapped[str] = mapped_column(String(13))
    razon_social: Mapped[str] = mapped_column(String(150))
    contacto: Mapped[str | None] = mapped_column(String(100))
    # Datos de contacto: se guardan cifrados con AES-256-GCM (ver app/core/cifrado.py)
    telefono: Mapped[str | None] = mapped_column(TextoCifrado)
    correo: Mapped[str | None] = mapped_column(TextoCifrado)
    direccion: Mapped[str | None] = mapped_column(TextoCifrado)
    activo: Mapped[bool] = mapped_column(Boolean, server_default="true")
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OrdenCompra(Base):
    __tablename__ = "ordenes_compra"
    __table_args__ = ESQUEMA

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    numero: Mapped[str] = mapped_column(String(20), server_default=FetchedValue())
    proveedor_id: Mapped[int] = mapped_column(ForeignKey("compras.proveedores.id"))
    bodega_id: Mapped[int] = mapped_column(ForeignKey("inventario.bodegas.id"))
    usuario_id: Mapped[int] = mapped_column(ForeignKey("seguridad.usuarios.id"))
    fecha_emision: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    fecha_recepcion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    estado: Mapped[str] = mapped_column(String(15), server_default="PENDIENTE")
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")
    impuesto: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")
    observacion: Mapped[str | None] = mapped_column(String(255))

    detalles: Mapped[list["DetalleOrdenCompra"]] = relationship(
        back_populates="orden", lazy="selectin", order_by="DetalleOrdenCompra.id"
    )
    proveedor: Mapped[Proveedor] = relationship(lazy="joined")
    bodega: Mapped[Bodega] = relationship(lazy="joined")
    usuario: Mapped[Usuario] = relationship(lazy="joined")


class DetalleOrdenCompra(Base):
    __tablename__ = "detalle_orden_compra"
    __table_args__ = ESQUEMA

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    orden_compra_id: Mapped[int] = mapped_column(ForeignKey("compras.ordenes_compra.id"))
    producto_id: Mapped[int] = mapped_column(ForeignKey("catalogo.productos.id"))
    cantidad: Mapped[int] = mapped_column(Integer)
    costo_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    porcentaje_iva: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), Computed("round(cantidad * costo_unitario, 2)"))
    impuesto: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), Computed("round(cantidad * costo_unitario * porcentaje_iva / 100, 2)")
    )

    orden: Mapped[OrdenCompra] = relationship(back_populates="detalles")
    producto: Mapped[Producto] = relationship(lazy="joined")
