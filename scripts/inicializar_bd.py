"""Crea la base de datos de TiendaSys y ejecuta los scripts SQL en orden.

Uso:
    python scripts/inicializar_bd.py            # crea la BD si no existe y aplica los scripts
    python scripts/inicializar_bd.py --reset    # elimina la BD y la vuelve a crear desde cero

Los scripts de sql/ son idempotentes, así que ejecutar este programa varias
veces no produce errores ni duplica datos.
"""
import argparse
import sys
from pathlib import Path

import psycopg
from psycopg import sql

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from app.config import config  # noqa: E402
from scripts import cifrar_datos  # noqa: E402

CARPETA_SQL = RAIZ / "sql"


def conectar(base: str, autocommit: bool = False) -> psycopg.Connection:
    return psycopg.connect(
        host=config.db_host,
        port=config.db_puerto,
        user=config.db_usuario,
        password=config.db_contrasena,
        dbname=base,
        autocommit=autocommit,
        application_name="TiendaSys-inicializador",
    )


def crear_base_de_datos(reset: bool) -> None:
    with conectar("postgres", autocommit=True) as conexion:
        existe = conexion.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (config.db_nombre,)
        ).fetchone()
        if existe and reset:
            print(f"  - Eliminando la base de datos '{config.db_nombre}' (--reset)...")
            conexion.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(config.db_nombre))
            )
            existe = None
        if existe:
            print(f"  - La base de datos '{config.db_nombre}' ya existe.")
        else:
            conexion.execute(
                sql.SQL("CREATE DATABASE {} ENCODING 'UTF8' TEMPLATE template0").format(
                    sql.Identifier(config.db_nombre)
                )
            )
            print(f"  - Base de datos '{config.db_nombre}' creada.")


def ejecutar_scripts() -> None:
    scripts = sorted(CARPETA_SQL.glob("[0-9][0-9]_*.sql"))
    with conectar(config.db_nombre) as conexion:
        for script in scripts:
            try:
                conexion.execute(script.read_text(encoding="utf-8"))
                conexion.commit()
                print(f"  [OK] {script.name}")
            except psycopg.Error as exc:
                conexion.rollback()
                print(f"  [ERROR] {script.name}: {exc}")
                raise SystemExit(1) from exc


def mostrar_resumen() -> None:
    with conectar(config.db_nombre) as conexion:
        filas = conexion.execute(
            """
            SELECT table_schema, table_name,
                   (xpath('/row/c/text()', query_to_xml(
                       format('SELECT count(*) AS c FROM %I.%I', table_schema, table_name),
                       false, true, '')))[1]::text::int AS filas
            FROM information_schema.tables
            WHERE table_schema IN ('seguridad', 'catalogo', 'inventario', 'compras', 'ventas', 'auditoria')
              AND table_type = 'BASE TABLE'
            ORDER BY table_schema, table_name
            """
        ).fetchall()
    print("\n  Esquema      Tabla                      Filas")
    print("  " + "-" * 46)
    for esquema, tabla, total in filas:
        print(f"  {esquema:<12} {tabla:<26} {total:>5}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="eliminar y recrear la base de datos")
    args = parser.parse_args()

    print(f"Servidor PostgreSQL: {config.db_host}:{config.db_puerto} (usuario {config.db_usuario})")
    try:
        print("1) Base de datos")
        crear_base_de_datos(args.reset)
        print("2) Scripts SQL")
        ejecutar_scripts()
        print("3) Cifrado de datos sensibles (AES-256-GCM)")
        cifrar_datos.main()
        print("4) Resumen")
        mostrar_resumen()
    except psycopg.OperationalError as exc:
        print(f"\nNo se pudo conectar a PostgreSQL: {exc}")
        print("Verifique que el servicio esté iniciado y que los datos del archivo .env sean correctos.")
        raise SystemExit(1) from exc
    print("\nBase de datos lista.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
