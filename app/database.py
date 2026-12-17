"""Conexión a PostgreSQL con SQLAlchemy."""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import config

# Motor principal: operaciones de negocio.
engine = create_engine(
    config.url_sqlalchemy,
    pool_pre_ping=True,
    connect_args={"application_name": "TiendaSys-API"},
)

# Motor independiente para escribir en auditoria.log_errores. Usa sus propias
# conexiones, así el registro del error vive en una transacción distinta y no
# se pierde con el rollback de la operación de negocio que falló.
engine_auditoria = create_engine(
    config.url_sqlalchemy,
    pool_pre_ping=True,
    pool_size=2,
    max_overflow=3,
    connect_args={"application_name": "TiendaSys-Auditoria"},
)

SesionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def obtener_db() -> Iterator[Session]:
    db = SesionLocal()
    try:
        yield db
    finally:
        db.close()
