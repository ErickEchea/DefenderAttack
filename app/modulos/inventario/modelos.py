from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.modulos.catalogo.modelos import Producto
from app.modulos.seguridad.modelos import Usuario

ESQUEMA = {"schema": "inventario"}


class Bodega(Base):
    __tablename__ = "bodegas"
    __table_args__ = ESQUEMA

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nombre: Mapped[str] = mapped_column(String(100))
    direccion: Mapped[str | None] = mapped_column(String(255))
    activo: Mapped[bool] = mapped_column(Boolean, server_default="true")
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Stock(Base):
    __tablename__ = "stock"
    __table_args__ = ESQUEMA

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    producto_id: Mapped[int] = mapped_column(ForeignKey("catalogo.productos.id"))
    bodega_id: Mapped[int] = mapped_column(ForeignKey("inventario.bodegas.id"))
    cantidad: Mapped[int] = mapped_column(Integer, server_default="0")
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    producto: Mapped[Producto] = relationship(lazy="joined")
    bodega: Mapped[Bodega] = relationship(lazy="joined")

    @property
    def producto_codigo(self) -> str:
        return self.producto.codigo

    @property
    def producto_nombre(self) -> str:
        return self.producto.nombre

    @property
    def bodega_codigo(self) -> str:
        return self.bodega.codigo


class MovimientoInventario(Base):
    __tablename__ = "movimientos_inventario"
    __table_args__ = ESQUEMA

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    producto_id: Mapped[int] = mapped_column(ForeignKey("catalogo.productos.id"))
    bodega_id: Mapped[int] = mapped_column(ForeignKey("inventario.bodegas.id"))
    tipo: Mapped[str] = mapped_column(String(20))
    cantidad: Mapped[int] = mapped_column(Integer)
    stock_anterior: Mapped[int] = mapped_column(Integer)
    stock_resultante: Mapped[int] = mapped_column(Integer)
    referencia_tipo: Mapped[str] = mapped_column(String(30))
    referencia_id: Mapped[int | None] = mapped_column(BigInteger)
    observacion: Mapped[str | None] = mapped_column(String(255))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("seguridad.usuarios.id"))
    fecha_hora: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    producto: Mapped[Producto] = relationship(lazy="joined")
    bodega: Mapped[Bodega] = relationship(lazy="joined")
    usuario: Mapped[Usuario | None] = relationship(lazy="joined")
