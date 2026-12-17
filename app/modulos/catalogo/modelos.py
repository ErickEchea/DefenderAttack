from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

ESQUEMA = {"schema": "catalogo"}


class Categoria(Base):
    __tablename__ = "categorias"
    __table_args__ = ESQUEMA

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80))
    descripcion: Mapped[str | None] = mapped_column(String(255))
    activo: Mapped[bool] = mapped_column(Boolean, server_default="true")
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Marca(Base):
    __tablename__ = "marcas"
    __table_args__ = ESQUEMA

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80))
    pais_origen: Mapped[str | None] = mapped_column(String(60))
    activo: Mapped[bool] = mapped_column(Boolean, server_default="true")
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Producto(Base):
    __tablename__ = "productos"
    __table_args__ = ESQUEMA

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    codigo: Mapped[str] = mapped_column(String(30))
    nombre: Mapped[str] = mapped_column(String(150))
    descripcion: Mapped[str | None] = mapped_column(Text)
    categoria_id: Mapped[int] = mapped_column(ForeignKey("catalogo.categorias.id"))
    marca_id: Mapped[int | None] = mapped_column(ForeignKey("catalogo.marcas.id"))
    precio_compra: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")
    precio_venta: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    porcentaje_iva: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default="15")
    stock_minimo: Mapped[int] = mapped_column(Integer, server_default="0")
    activo: Mapped[bool] = mapped_column(Boolean, server_default="true")
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    categoria: Mapped[Categoria] = relationship(lazy="joined")
    marca: Mapped[Marca | None] = relationship(lazy="joined")
