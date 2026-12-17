"""Prueba el mecanismo de auditoría de TiendaSys de punta a punta.

1. Ejecuta operaciones EXITOSAS contra la API  -> deben llegar a auditoria.log_movimientos
2. Provoca ERRORES a propósito                 -> deben llegar a auditoria.log_errores
3. Hace un cambio directo por SQL              -> lo registra el TRIGGER (origen = 'TRIGGER')
4. Verifica rollback, enmascarado de contraseñas y ausencia de duplicados APP/TRIGGER
5. Imprime el contenido de ambas tablas de auditoría

Uso:
    python scripts/probar_auditoria.py              # usa la API levantada en API_URL (.env)
    python scripts/probar_auditoria.py --en-proceso # sin servidor: usa TestClient de FastAPI
"""
import argparse
import random
import sys
from pathlib import Path

import httpx
import psycopg

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from app.config import config  # noqa: E402

VERIFICACIONES: list[tuple[bool, str]] = []


# ----------------------------------------------------------------------------- utilidades
def bd() -> psycopg.Connection:
    return psycopg.connect(host=config.db_host, port=config.db_puerto, user=config.db_usuario,
                           password=config.db_contrasena, dbname=config.db_nombre, autocommit=True,
                           application_name="psql-prueba-directa")


def valor(sql: str, parametros=()):
    with bd() as c:
        return c.execute(sql, parametros).fetchone()[0]


def verificar(condicion: bool, descripcion: str) -> bool:
    VERIFICACIONES.append((condicion, descripcion))
    print(f"      {'[OK]   ' if condicion else '[FALLO]'} {descripcion}")
    return condicion


def cabeceras(usuario: str | None = None, ip: str = "192.168.1.10", token: str | None = None) -> dict:
    h = {"X-Forwarded-For": ip, "User-Agent": "TiendaSys-PruebaAuditoria/1.0"}
    if usuario:
        h["X-Usuario"] = usuario
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def paso(titulo: str, respuesta: httpx.Response, esperado: int) -> dict:
    cuerpo = respuesta.json() if respuesta.content else {}
    detalle = cuerpo.get("detail") if isinstance(cuerpo, dict) else None
    extra = ""
    if isinstance(detalle, dict):
        extra = f" -> codigo={detalle.get('codigo')} id_error={detalle.get('id_error')}"
    print(f"  {respuesta.request.method:6} {respuesta.request.url.path:<40} HTTP {respuesta.status_code}{extra}")
    verificar(respuesta.status_code == esperado, f"{titulo}: se esperaba HTTP {esperado}")
    return cuerpo


def verificar_error(cuerpo: dict, codigo_esperado: str, titulo: str) -> None:
    detalle = cuerpo.get("detail", {}) if isinstance(cuerpo, dict) else {}
    id_error = detalle.get("id_error") if isinstance(detalle, dict) else None
    if id_error is None:
        # errores 422 de validación: se buscan por código en la tabla
        id_error = valor("SELECT max(id) FROM auditoria.log_errores WHERE codigo_error = %s", (codigo_esperado,))
    codigo = valor("SELECT codigo_error FROM auditoria.log_errores WHERE id = %s", (id_error,)) if id_error else None
    verificar(codigo == codigo_esperado,
              f"{titulo}: registrado en log_errores #{id_error} con codigo_error={codigo_esperado}")


def crear_cliente_http(en_proceso: bool):
    if not en_proceso:
        try:
            httpx.get(f"{config.api_url}/api/salud", timeout=3).raise_for_status()
            print(f"Usando la API en {config.api_url}\n")
            return httpx.Client(base_url=config.api_url, timeout=30)
        except httpx.HTTPError:
            print(f"AVISO: la API no responde en {config.api_url}; se usa TestClient (en proceso).\n")
    import warnings
    warnings.filterwarnings("ignore", message=".*httpx.*")   # aviso de deprecación de starlette.testclient
    from fastapi.testclient import TestClient

    from app.main import app
    return TestClient(app, client=("127.0.0.1", 50000))


def imprimir_tabla(titulo: str, columnas: list[tuple[str, int]], filas: list[tuple]) -> None:
    print(f"\n{titulo}")
    encabezado = " | ".join(nombre.ljust(ancho) for nombre, ancho in columnas)
    print(encabezado)
    print("-" * len(encabezado))
    for fila in filas:
        celdas = []
        for (_, ancho), dato in zip(columnas, fila):
            texto = "" if dato is None else str(dato).replace("\n", " ")
            celdas.append((texto[:ancho - 1] + "…") if len(texto) > ancho else texto.ljust(ancho))
        print(" | ".join(celdas))


# ----------------------------------------------------------------------------- pruebas
def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--en-proceso", action="store_true", help="no usar servidor; usar TestClient")
    args = parser.parse_args()
    api = crear_cliente_http(args.en_proceso)

    mov_inicial = valor("SELECT coalesce(max(id), 0) FROM auditoria.log_movimientos")
    err_inicial = valor("SELECT coalesce(max(id), 0) FROM auditoria.log_errores")
    cedula = f"17{random.randint(10_000_000, 99_999_999)}"

    # ================================================================ OPERACIONES EXITOSAS
    print("=" * 100)
    print("1) OPERACIONES EXITOSAS (bloque try -> auditoria.log_movimientos)")
    print("=" * 100)

    r = paso("Login de admin", api.post("/api/seguridad/login", json={"nombre_usuario": "admin", "contrasena": "Admin123!"},
                                        headers=cabeceras(ip="10.0.0.5")), 200)
    token_admin = r["token"]

    paso("Listar productos", api.get("/api/catalogo/productos", headers=cabeceras(token=token_admin, ip="10.0.0.5")), 200)

    cliente = paso("Crear cliente", api.post("/api/ventas/clientes", headers=cabeceras("jperez", "192.168.1.20"), json={
        "tipo_identificacion": "CEDULA", "identificacion": cedula, "nombres": "Daniela",
        "apellidos": "Vásconez Ruiz", "correo": "daniela.vasconez@correo.com", "telefono": "0998877665"}), 201)

    producto_antes = api.get("/api/catalogo/productos/2", headers=cabeceras("admin", "10.0.0.5")).json()
    paso("Actualizar precio de producto", api.put("/api/catalogo/productos/2", headers=cabeceras(token=token_admin,
         ip="10.0.0.5"), json={"precio_venta": round(float(producto_antes["precio_venta"]) + 0.5, 2)}), 200)

    stock_p2 = valor("SELECT cantidad FROM inventario.stock WHERE producto_id = 2 AND bodega_id = 1")
    factura = paso("Crear factura", api.post("/api/ventas/facturas", headers=cabeceras("jperez", "192.168.1.20"), json={
        "cliente_id": cliente["id"], "bodega_id": 1,
        "detalles": [{"producto_id": 2, "cantidad": 2}, {"producto_id": 8, "cantidad": 1, "descuento": 0.75}]}), 201)
    verificar(valor("SELECT cantidad FROM inventario.stock WHERE producto_id = 2 AND bodega_id = 1") == stock_p2 - 2,
              f"La factura {factura['numero']} descontó 2 unidades del producto 2 ({stock_p2} -> {stock_p2 - 2})")
    verificar(valor("SELECT count(*) FROM inventario.movimientos_inventario WHERE referencia_tipo = 'FACTURA' "
                    "AND referencia_id = %s", (factura["id"],)) == 2,
              "Se registraron 2 movimientos de kardex para la factura (misma transacción)")

    paso("Registrar pago", api.post(f"/api/ventas/facturas/{factura['id']}/pagos", headers=cabeceras("jperez",
         "192.168.1.20"), json={"metodo": "EFECTIVO", "monto": factura["total"]}), 201)

    orden = paso("Crear orden de compra", api.post("/api/compras/ordenes", headers=cabeceras("atorres", "192.168.1.30"),
                 json={"proveedor_id": 2, "bodega_id": 1, "observacion": "Prueba de auditoría",
                       "detalles": [{"producto_id": 9, "cantidad": 5, "costo_unitario": 31.00}]}), 201)
    stock_p9 = valor("SELECT cantidad FROM inventario.stock WHERE producto_id = 9 AND bodega_id = 1")
    paso("Recibir orden de compra", api.post(f"/api/compras/ordenes/{orden['id']}/recibir",
                                             headers=cabeceras("cgarcia", "192.168.1.40")), 200)
    verificar(valor("SELECT cantidad FROM inventario.stock WHERE producto_id = 9 AND bodega_id = 1") == stock_p9 + 5,
              f"Recibir {orden['numero']} aumentó el stock del producto 9 ({stock_p9} -> {stock_p9 + 5})")

    categoria = paso("Crear categoría temporal", api.post("/api/catalogo/categorias", headers=cabeceras(
        token=token_admin, ip="10.0.0.5"), json={"nombre": f"Temporal {cedula}"}), 201)
    paso("Eliminar categoría temporal", api.delete(f"/api/catalogo/categorias/{categoria['id']}",
                                                   headers=cabeceras(token=token_admin, ip="10.0.0.5")), 200)
    paso("Ajuste de inventario", api.post("/api/inventario/ajustes", headers=cabeceras("cgarcia", "192.168.1.40"),
         json={"producto_id": 11, "bodega_id": 1, "cantidad": 3, "observacion": "Conteo físico"}), 201)
    paso("Consultar resumen de auditoría", api.get("/api/auditoria/resumen", headers=cabeceras("lruiz", "192.168.1.50")),
         200)
    paso("Logout de admin", api.post("/api/seguridad/logout", headers=cabeceras(token=token_admin, ip="10.0.0.5")), 200)

    # ================================================================ ERRORES PROVOCADOS
    print("\n" + "=" * 100)
    print("2) ERRORES PROVOCADOS (bloque catch -> auditoria.log_errores)")
    print("=" * 100)

    r = paso("Cliente duplicado (UNIQUE)", api.post("/api/ventas/clientes", headers=cabeceras("mlopez", "192.168.1.21"),
             json={"identificacion": cedula, "nombres": "Duplicado"}), 409)
    verificar_error(r, "23505", "Violación UNIQUE")

    facturas_antes = valor("SELECT count(*) FROM ventas.facturas")
    stock_p1 = valor("SELECT cantidad FROM inventario.stock WHERE producto_id = 1 AND bodega_id = 1")
    r = paso("Factura con stock insuficiente", api.post("/api/ventas/facturas", headers=cabeceras("jperez",
             "192.168.1.20"), json={"cliente_id": cliente["id"], "bodega_id": 1, "detalles": [
                 {"producto_id": 3, "cantidad": 1}, {"producto_id": 1, "cantidad": 99999}]}), 409)
    verificar_error(r, "STOCK_INSUFICIENTE", "Stock insuficiente")
    verificar(valor("SELECT count(*) FROM ventas.facturas") == facturas_antes,
              "ROLLBACK: no quedó ninguna factura a medias")
    verificar(valor("SELECT cantidad FROM inventario.stock WHERE producto_id = 1 AND bodega_id = 1") == stock_p1,
              "ROLLBACK: el stock no cambió (la línea del producto 3 también se deshizo)")

    r = paso("Factura con cliente inexistente (FK)", api.post("/api/ventas/facturas", headers=cabeceras("mlopez",
             "192.168.1.21"), json={"cliente_id": 999999, "detalles": [{"producto_id": 2, "cantidad": 1}]}), 409)
    verificar_error(r, "23503", "Llave foránea inexistente (cliente)")

    r = paso("Producto con categoría inexistente (FK)", api.post("/api/catalogo/productos", headers=cabeceras("admin",
             "10.0.0.5"), json={"codigo": f"PRD-X{cedula}", "nombre": "Producto huérfano", "categoria_id": 9999,
                                "precio_venta": 10}), 409)
    verificar_error(r, "23503", "Llave foránea inexistente (categoría)")

    r = paso("Eliminar categoría con productos (FK)", api.delete("/api/catalogo/categorias/1",
             headers=cabeceras("admin", "10.0.0.5")), 409)
    verificar_error(r, "23001", "Eliminar registro referenciado (FK con ON DELETE RESTRICT)")

    r = paso("Cédula con formato inválido (CHECK)", api.post("/api/ventas/clientes", headers=cabeceras("mlopez",
             "192.168.1.21"), json={"identificacion": "12345", "nombres": "Cédula corta"}), 422)
    verificar_error(r, "23514", "Violación CHECK")

    r = paso("Login con contraseña incorrecta", api.post("/api/seguridad/login", headers=cabeceras(ip="203.0.113.77"),
             json={"nombre_usuario": "admin", "contrasena": "adivina123"}), 401)
    verificar_error(r, "CREDENCIALES_INVALIDAS", "Login fallido")
    fila = None
    with bd() as c:
        fila = c.execute("SELECT usuario, host(ip_origen), datos_entrada->>'contrasena' FROM auditoria.log_errores "
                         "WHERE id = %s", (r["detail"]["id_error"],)).fetchone()
    verificar(fila == ("admin", "203.0.113.77", "********"),
              f"Login fallido guarda usuario intentado, IP de X-Forwarded-For y contraseña enmascarada: {fila}")

    r = paso("Recibir una orden ya recibida", api.post(f"/api/compras/ordenes/{orden['id']}/recibir",
             headers=cabeceras("cgarcia", "192.168.1.40")), 409)
    verificar_error(r, "ESTADO_INVALIDO", "Regla de negocio (estado)")

    r = paso("Factura con cantidad 0 (validación)", api.post("/api/ventas/facturas", headers=cabeceras("jperez",
             "192.168.1.20"), json={"cliente_id": cliente["id"], "detalles": [{"producto_id": 2, "cantidad": 0}]}),
             422)
    verificar_error(r, "VALIDACION", "Validación de datos de entrada (422)")

    r = paso("Consultar factura inexistente", api.get("/api/ventas/facturas/999999", headers=cabeceras("lruiz",
             "192.168.1.50")), 404)
    verificar_error(r, "NO_ENCONTRADO", "Registro no encontrado")

    # ================================================================ TRIGGERS
    print("\n" + "=" * 100)
    print("3) CAMBIO DIRECTO EN LA BD (sin la API) -> lo registra el TRIGGER")
    print("=" * 100)
    with bd() as c:
        c.execute("UPDATE catalogo.productos SET stock_minimo = stock_minimo + 1 WHERE codigo = 'PRD-0012'")
    print("  UPDATE catalogo.productos SET stock_minimo = stock_minimo + 1 WHERE codigo = 'PRD-0012'  (psycopg)")
    with bd() as c:
        trigger = c.execute(
            "SELECT datos_anteriores->>'stock_minimo', datos_nuevos->>'stock_minimo' FROM auditoria.log_movimientos "
            "WHERE origen = 'TRIGGER' AND tabla_afectada = 'productos' AND id > %s ORDER BY id DESC LIMIT 1",
            (mov_inicial,)).fetchone()
        duplicados = c.execute("SELECT count(*) FROM auditoria.log_movimientos WHERE origen = 'TRIGGER' AND id > %s "
                               "AND tabla_afectada <> 'productos'", (mov_inicial,)).fetchone()[0]
    verificar(trigger is not None, f"El trigger registró el cambio directo con datos anteriores/nuevos: {trigger}")
    verificar(duplicados == 0, "Las operaciones hechas por la API NO generaron filas TRIGGER duplicadas")

    # ================================================================ CONTENIDO DE LAS TABLAS
    with bd() as c:
        movimientos = c.execute("""
            SELECT id, fecha, hora, usuario, host(ip_origen), origen, operacion,
                   modulo || '.' || coalesce(tabla_afectada, '-'), registro_id, accion_realizada
            FROM auditoria.log_movimientos WHERE id > %s ORDER BY id""", (mov_inicial,)).fetchall()
        errores = c.execute("""
            SELECT id, fecha, hora, usuario, host(ip_origen), operacion,
                   modulo || '.' || coalesce(tabla_afectada, '-'), codigo_error, codigo_http, tipo_excepcion,
                   mensaje_error
            FROM auditoria.log_errores WHERE id > %s ORDER BY id""", (err_inicial,)).fetchall()

    imprimir_tabla(f"auditoria.log_movimientos  ({len(movimientos)} filas nuevas en esta ejecución)",
                   [("id", 5), ("fecha", 10), ("hora", 8), ("usuario", 13), ("ip", 13), ("origen", 7),
                    ("operacion", 9), ("modulo.tabla", 30), ("reg", 5), ("accion_realizada", 70)], movimientos)
    imprimir_tabla(f"auditoria.log_errores  ({len(errores)} filas nuevas en esta ejecución)",
                   [("id", 4), ("fecha", 10), ("hora", 8), ("usuario", 7), ("ip", 13), ("operacion", 9),
                    ("modulo.tabla", 22), ("codigo", 22), ("http", 4), ("tipo_excepcion", 58),
                    ("mensaje_error", 60)], errores)

    # ================================================================ RESUMEN
    print("\n" + "=" * 100)
    verificar(len(movimientos) > 0, "auditoria.log_movimientos se llenó")
    verificar(len(errores) >= 10, "auditoria.log_errores se llenó con los 10 errores provocados")
    exitos = sum(1 for ok, _ in VERIFICACIONES if ok)
    print(f"\nRESULTADO: {exitos}/{len(VERIFICACIONES)} verificaciones correctas")
    return 0 if exitos == len(VERIFICACIONES) else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
