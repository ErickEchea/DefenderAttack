"""Cifra con AES-256-GCM los datos que quedaron en texto plano antes de activar el cifrado.

Uso:
    python scripts/cifrar_datos.py

Es idempotente: los valores que ya empiezan con 'aes256gcm:' no se vuelven a cifrar.
"""
import sys
from pathlib import Path

import psycopg
from psycopg import sql

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from app.config import config  # noqa: E402
from app.core.cifrado import PREFIJO, cifrar  # noqa: E402

COLUMNAS_CIFRADAS = {
    ("ventas", "clientes"): ("correo", "telefono", "direccion"),
    ("compras", "proveedores"): ("correo", "telefono", "direccion"),
}


def cifrar_tabla(conexion: psycopg.Connection, esquema: str, tabla: str, columnas: tuple[str, ...]) -> int:
    nombre = sql.Identifier(esquema, tabla)
    pendientes = sql.SQL(" OR ").join(
        sql.SQL("({c} IS NOT NULL AND {c} NOT LIKE {p})").format(c=sql.Identifier(c), p=sql.Literal(PREFIJO + "%"))
        for c in columnas
    )
    filas = conexion.execute(
        sql.SQL("SELECT id, {cols} FROM {t} WHERE {f}").format(
            cols=sql.SQL(", ").join(map(sql.Identifier, columnas)), t=nombre, f=pendientes)
    ).fetchall()
    actualizar = sql.SQL("UPDATE {t} SET {asig} WHERE id = %s").format(
        t=nombre, asig=sql.SQL(", ").join(sql.SQL("{} = %s").format(sql.Identifier(c)) for c in columnas))
    for id_, *valores in filas:
        conexion.execute(actualizar, [*(cifrar(v) for v in valores), id_])
    return len(filas)


def main() -> None:
    with psycopg.connect(host=config.db_host, port=config.db_puerto, user=config.db_usuario,
                         password=config.db_contrasena, dbname=config.db_nombre,
                         application_name="TiendaSys-cifrado") as conexion:
        # Los triggers de auditoría no deben copiar el texto plano anterior a log_movimientos
        conexion.execute("SELECT set_config('tiendasys.origen', 'APP', true)")
        for (esquema, tabla), columnas in COLUMNAS_CIFRADAS.items():
            total = cifrar_tabla(conexion, esquema, tabla, columnas)
            print(f"  - {esquema}.{tabla}: {total} fila(s) cifrada(s)")
        conexion.commit()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
