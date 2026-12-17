"""Prueba la aplicación web de TiendaSys y su conexión con la auditoría.

Recorre la web como lo haría una persona (login, formularios con CSRF, etc.):
  1. Login fallido y login correcto              -> log_errores / log_movimientos (LOGIN)
  2. Crear cliente, crear factura, pagar, orden de compra y recepción
  3. Errores provocados: stock insuficiente, usuario duplicado, validación y CSRF
  4. Control de acceso por rol (vendedor y bodeguero) -> 403 auditado
  5. Pantallas de auditoría, detalle de error y exportación CSV
  6. Logout                                       -> log_movimientos (LOGOUT)
y muestra cómo quedaron auditoria.log_movimientos y auditoria.log_errores.

Uso:
    python scripts/probar_web.py                              # en proceso (TestClient de FastAPI)
    python scripts/probar_web.py --url http://127.0.0.1:8000  # contra el servidor levantado con uvicorn
"""
import argparse
import random
import re
import sys
import warnings
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ.parent))
sys.path.insert(0, str(RAIZ))

from probar_auditoria import VERIFICACIONES, bd, imprimir_tabla, valor, verificar  # noqa: E402

IP_ADMIN, IP_VENDEDOR, IP_BODEGUERO, IP_EXTRANA = "192.168.50.10", "192.168.50.21", "192.168.50.31", "203.0.113.99"


class Navegador:
    """Cliente con cookies que imita a un navegador (guarda la sesión y el token CSRF)."""

    def __init__(self, url: str | None, ip: str):
        cabeceras = {"X-Forwarded-For": ip, "User-Agent": "Mozilla/5.0 (TiendaSys-PruebaWeb)"}
        if url:
            self.cliente = httpx.Client(base_url=url, headers=cabeceras, timeout=30)
        else:
            warnings.filterwarnings("ignore", message=".*httpx.*")
            from fastapi.testclient import TestClient

            from app.main import app
            self.cliente = TestClient(app, headers=cabeceras, client=("127.0.0.1", 50000))
        self.csrf = ""

    def get(self, ruta: str) -> httpx.Response:
        r = self.cliente.get(ruta, follow_redirects=False)
        encontrado = re.search(r'name="csrf_token" value="([^"]+)"', r.text)
        if encontrado:
            self.csrf = encontrado.group(1)
        return r

    def post(self, ruta: str, datos: dict | list, csrf: str | None = None) -> httpx.Response:
        campos = list(datos.items()) if isinstance(datos, dict) else list(datos)
        campos.append(("csrf_token", self.csrf if csrf is None else csrf))
        cuerpo = "&".join(f"{httpx.QueryParams({k: str(v)})}" for k, v in campos)
        return self.cliente.post(ruta, content=cuerpo, follow_redirects=False,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})

    def login(self, usuario: str, contrasena: str) -> httpx.Response:
        self.get("/login")
        r = self.post("/login", {"nombre_usuario": usuario, "contrasena": contrasena})
        if r.status_code == 303:
            self.get("/")   # obtiene el nuevo token CSRF de la sesión autenticada
        return r


def ultimo_error() -> tuple:
    with bd() as c:
        return c.execute("SELECT id, usuario, host(ip_origen), codigo_error, codigo_http, datos_entrada "
                         "FROM auditoria.log_errores ORDER BY id DESC LIMIT 1").fetchone()


def ultimo_movimiento(operacion: str, tabla: str) -> tuple | None:
    with bd() as c:
        return c.execute("SELECT id, usuario, host(ip_origen), accion_realizada FROM auditoria.log_movimientos "
                         "WHERE operacion = %s AND tabla_afectada = %s ORDER BY id DESC LIMIT 1",
                         (operacion, tabla)).fetchone()


def titulo(texto: str) -> None:
    print("\n" + "=" * 100 + f"\n{texto}\n" + "=" * 100)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", help="URL del servidor (si se omite, se usa TestClient en proceso)")
    args = parser.parse_args()
    print(f"Probando la web {'en ' + args.url if args.url else 'en proceso (TestClient)'}")

    mov_inicial = valor("SELECT coalesce(max(id), 0) FROM auditoria.log_movimientos")
    err_inicial = valor("SELECT coalesce(max(id), 0) FROM auditoria.log_errores")
    admin = Navegador(args.url, IP_ADMIN)

    # ------------------------------------------------------------------ 1. login
    titulo("1) LOGIN")
    r = admin.get("/")
    verificar(r.status_code == 303 and "/login" in r.headers.get("location", ""),
              "Sin sesión, el dashboard redirige a /login")

    intruso = Navegador(args.url, IP_EXTRANA)
    r = intruso.login("admin", "clave-equivocada")
    verificar(r.status_code == 401 and "Usuario o contraseña incorrectos" in r.text,
              "Login fallido muestra 'Usuario o contraseña incorrectos'")
    e = ultimo_error()
    verificar(e[1:5] == ("admin", IP_EXTRANA, "CREDENCIALES_INVALIDAS", 401) and e[5]["contrasena"] == "********",
              f"Login fallido registrado en log_errores #{e[0]} con IP {e[2]} y contraseña enmascarada")

    r = admin.login("admin", "Admin123!")
    verificar(r.status_code == 303 and r.headers.get("location") == "/", "Login correcto redirige al dashboard")
    m = ultimo_movimiento("LOGIN", "sesiones")
    verificar(m[1:3] == ("admin", IP_ADMIN), f"LOGIN registrado en log_movimientos #{m[0]}: {m[3]}")
    r = admin.get("/")
    verificar(r.status_code == 200 and "Ventas del día" in r.text and "Administrador del Sistema" in r.text,
              "Dashboard muestra las tarjetas y el nombre del usuario conectado")

    # ------------------------------------------------------------------ 2. operaciones exitosas
    titulo("2) OPERACIONES EXITOSAS (try -> log_movimientos)")
    cedula = f"09{random.randint(10_000_000, 99_999_999)}"
    admin.get("/ventas/clientes/nuevo")
    r = admin.post("/ventas/clientes/nuevo", {"tipo_identificacion": "CEDULA", "identificacion": cedula,
                                              "nombres": "Camila", "apellidos": "Benítez Ortiz",
                                              "correo": "camila.benitez@correo.com", "telefono": "0991234567",
                                              "activo": "on"})
    cliente_id = valor("SELECT id FROM ventas.clientes WHERE identificacion = %s", (cedula,))
    verificar(r.status_code == 303 and cliente_id is not None, f"Crear cliente desde la web (id {cliente_id})")
    m = ultimo_movimiento("INSERT", "clientes")
    verificar(m[1:3] == ("admin", IP_ADMIN), f"INSERT de cliente en log_movimientos #{m[0]} (usuario de la sesión e IP)")

    stock_2 = valor("SELECT cantidad FROM inventario.stock WHERE producto_id = 2 AND bodega_id = 1")
    admin.get("/ventas/facturas/nueva")
    r = admin.post("/ventas/facturas/nueva", [("cliente_id", cliente_id), ("bodega_id", 1), ("observacion", "Venta web"),
                                              ("producto_id", 2), ("cantidad", 3), ("descuento", "0"),
                                              ("producto_id", 8), ("cantidad", 1), ("descuento", "0.50")])
    factura_id = int(r.headers.get("location", "/0").rstrip("/").split("/")[-1]) if r.status_code == 303 else None
    numero = valor("SELECT numero FROM ventas.facturas WHERE id = %s", (factura_id,)) if factura_id else None
    verificar(r.status_code == 303 and numero is not None, f"Crear factura desde la web ({numero})")
    verificar(valor("SELECT cantidad FROM inventario.stock WHERE producto_id = 2 AND bodega_id = 1") == stock_2 - 3,
              f"La factura descontó el stock del producto 2 ({stock_2} -> {stock_2 - 3})")
    detalle = admin.get(f"/ventas/facturas/{factura_id}")
    verificar(detalle.status_code == 200 and numero in detalle.text and "Se emitió la factura" in detalle.text,
              "El detalle de la factura se muestra con el mensaje de éxito")
    total = valor("SELECT total FROM ventas.facturas WHERE id = %s", (factura_id,))
    r = admin.post(f"/ventas/facturas/{factura_id}/pagos", {"metodo": "TARJETA", "monto": total, "referencia": "VOUCHER-WEB"})
    verificar(r.status_code == 303 and valor("SELECT estado FROM ventas.facturas WHERE id = %s", (factura_id,)) == "PAGADA",
              f"Registrar pago de $ {total} deja la factura PAGADA")

    admin.get("/compras/ordenes/nueva")
    r = admin.post("/compras/ordenes/nueva", [("proveedor_id", 1), ("bodega_id", 1), ("producto_id", 7),
                                              ("cantidad", 10), ("costo_unitario", "25.50")])
    orden_id = int(r.headers.get("location", "/0").split("/")[-1]) if r.status_code == 303 else None
    verificar(r.status_code == 303 and orden_id, f"Crear orden de compra desde la web (id {orden_id})")
    stock_7 = valor("SELECT cantidad FROM inventario.stock WHERE producto_id = 7 AND bodega_id = 1")
    admin.get(f"/compras/ordenes/{orden_id}")
    r = admin.post(f"/compras/ordenes/{orden_id}/recibir", {})
    verificar(valor("SELECT cantidad FROM inventario.stock WHERE producto_id = 7 AND bodega_id = 1") == stock_7 + 10,
              f"Botón 'Recibir orden' aumentó el stock del producto 7 ({stock_7} -> {stock_7 + 10})")

    # ------------------------------------------------------------------ 3. errores provocados
    titulo("3) ERRORES PROVOCADOS (catch -> rollback + log_errores)")
    facturas_antes = valor("SELECT count(*) FROM ventas.facturas")
    stock_1 = valor("SELECT cantidad FROM inventario.stock WHERE producto_id = 1 AND bodega_id = 1")
    stock_3 = valor("SELECT cantidad FROM inventario.stock WHERE producto_id = 3 AND bodega_id = 1")
    admin.get("/ventas/facturas/nueva")
    r = admin.post("/ventas/facturas/nueva", [("cliente_id", cliente_id), ("bodega_id", 1),
                                              ("producto_id", 3), ("cantidad", 1), ("descuento", "0"),
                                              ("producto_id", 1), ("cantidad", 99999), ("descuento", "0")])
    verificar(r.status_code == 400 and "No hay stock suficiente para el producto PRD-0001" in r.text,
              "Stock insuficiente: la pantalla muestra 'No hay stock suficiente para el producto PRD-0001 ...'")
    verificar("Traceback" not in r.text and "psycopg" not in r.text, "La pantalla NO muestra la traza técnica")
    e = ultimo_error()
    verificar(e[3] == "STOCK_INSUFICIENTE" and e[1] == "admin", f"Stock insuficiente registrado en log_errores #{e[0]}")
    verificar(valor("SELECT count(*) FROM ventas.facturas") == facturas_antes
              and valor("SELECT cantidad FROM inventario.stock WHERE producto_id = 1 AND bodega_id = 1") == stock_1
              and valor("SELECT cantidad FROM inventario.stock WHERE producto_id = 3 AND bodega_id = 1") == stock_3,
              "ROLLBACK: no se creó la factura ni cambió el stock (tampoco la línea válida del producto 3)")

    admin.get("/seguridad/usuarios/nuevo")
    r = admin.post("/seguridad/usuarios/nuevo", [("nombre_usuario", "jperez"), ("nombre_completo", "Juan Duplicado"),
                                                 ("correo", "otro.jperez@tiendasys.com"), ("contrasena", "Secreta123"),
                                                 ("activo", "on"), ("roles", 2)])
    verificar(r.status_code == 400 and "Ya existe un usuario con ese nombre de usuario" in r.text,
              "Usuario duplicado: la pantalla muestra 'Ya existe un usuario con ese nombre de usuario'")
    e = ultimo_error()
    verificar(e[3] == "23505" and e[5].get("contrasena") == "********",
              f"Usuario duplicado registrado en log_errores #{e[0]} (UNIQUE 23505, contraseña enmascarada)")
    verificar("Secreta123" not in r.text, "La contraseña no se devuelve en el formulario")

    r = admin.post("/ventas/facturas/nueva", [("cliente_id", cliente_id), ("bodega_id", 1)])
    verificar(r.status_code == 400 and "Productos: debe tener al menos 1 elemento" in r.text,
              "Validación del servidor: factura sin productos muestra un mensaje en español")
    verificar(ultimo_error()[3] == "VALIDACION", "La validación fallida también quedó en log_errores")

    r = admin.post("/ventas/clientes/nuevo", {"identificacion": "1234567890", "nombres": "Sin CSRF"}, csrf="token-falso")
    verificar(r.status_code == 403 and ultimo_error()[3] == "CSRF_INVALIDO",
              "Formulario con token CSRF inválido: 403 y registrado en log_errores")

    # ------------------------------------------------------------------ 4. control de acceso
    titulo("4) CONTROL DE ACCESO POR ROL")
    vendedor = Navegador(args.url, IP_VENDEDOR)
    vendedor.login("jperez", "Clave123!")
    verificar(vendedor.get("/ventas/facturas").status_code == 200, "Vendedor: puede entrar a ventas")
    verificar(vendedor.get("/catalogo/productos").status_code == 200, "Vendedor: puede consultar el catálogo")
    r = vendedor.get("/catalogo/productos/nuevo")
    verificar(r.status_code == 403, "Vendedor: NO puede crear productos (403)")
    r = vendedor.get("/auditoria/movimientos")
    verificar(r.status_code == 403 and "403 Acceso denegado" in r.text, "Vendedor: /auditoria muestra '403 Acceso denegado'")
    e = ultimo_error()
    verificar(e[1:5] == ("jperez", IP_VENDEDOR, "ACCESO_DENEGADO", 403), f"Acceso denegado auditado en log_errores #{e[0]}")
    verificar('href="/auditoria/movimientos"' not in vendedor.get("/").text,
              "Vendedor: el menú lateral no muestra el módulo de auditoría")

    bodeguero = Navegador(args.url, IP_BODEGUERO)
    bodeguero.login("cgarcia", "Clave123!")
    verificar(bodeguero.get("/inventario/stock").status_code == 200 and bodeguero.get("/compras/ordenes").status_code == 200,
              "Bodeguero: puede entrar a inventario y compras")
    verificar(bodeguero.get("/ventas/facturas").status_code == 403 and ultimo_error()[1] == "cgarcia",
              "Bodeguero: /ventas/facturas da 403 y queda auditado")

    # ------------------------------------------------------------------ 5. auditoría
    titulo("5) PANTALLAS DE AUDITORÍA (administrador)")
    r = admin.get("/auditoria/movimientos?usuario=admin&operacion=INSERT")
    verificar(r.status_code == 200 and "Creó cliente" in r.text, "Vista Movimientos con filtros (usuario y operación)")
    r = admin.get("/auditoria/errores?codigo_error=STOCK_INSUFICIENTE")
    verificar(r.status_code == 200 and "STOCK_INSUFICIENTE" in r.text, "Vista Errores filtrada por código")
    id_error = valor("SELECT max(id) FROM auditoria.log_errores WHERE codigo_error = 'STOCK_INSUFICIENTE'")
    r = admin.get(f"/auditoria/errores/{id_error}")
    verificar(r.status_code == 200 and "Traceback" in r.text and "Datos de entrada" in r.text,
              "Detalle del error muestra mensaje, código, traza y datos de entrada (solo para el administrador)")
    r = admin.get("/auditoria/errores.csv?modulo=ventas")
    verificar(r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
              and "accion_intentada" in r.text.splitlines()[0], "Exportar errores a CSV")
    r = admin.get("/auditoria/movimientos.csv")
    verificar(r.status_code == 200 and "accion_realizada" in r.text.splitlines()[0], "Exportar movimientos a CSV")

    # ------------------------------------------------------------------ 6. logout
    titulo("6) LOGOUT")
    for nav in (vendedor, bodeguero):
        nav.post("/logout", {})
    r = admin.post("/logout", {})
    verificar(r.status_code == 303 and r.headers.get("location") == "/login", "Salir redirige al login")
    m = ultimo_movimiento("LOGOUT", "sesiones")
    verificar(m[1] == "admin", f"LOGOUT registrado en log_movimientos #{m[0]}")
    verificar(admin.get("/").status_code == 303, "Después de salir, el dashboard vuelve a pedir login")

    # ------------------------------------------------------------------ tablas de auditoría
    with bd() as c:
        movimientos = c.execute("""
            SELECT id, fecha, hora, usuario, host(ip_origen), origen, operacion,
                   modulo || '.' || coalesce(tabla_afectada, '-'), registro_id, accion_realizada
            FROM auditoria.log_movimientos WHERE id > %s AND operacion <> 'SELECT' ORDER BY id""",
                                (mov_inicial,)).fetchall()
        consultas = c.execute("SELECT count(*) FROM auditoria.log_movimientos WHERE id > %s AND operacion = 'SELECT'",
                              (mov_inicial,)).fetchone()[0]
        errores = c.execute("""
            SELECT id, fecha, hora, usuario, host(ip_origen), operacion,
                   modulo || '.' || coalesce(tabla_afectada, '-'), codigo_error, codigo_http, accion_intentada, mensaje_error
            FROM auditoria.log_errores WHERE id > %s ORDER BY id""", (err_inicial,)).fetchall()

    imprimir_tabla(f"auditoria.log_movimientos: {len(movimientos)} operaciones de escritura/sesión nuevas "
                   f"(+ {consultas} consultas SELECT de pantallas, omitidas aquí)",
                   [("id", 5), ("fecha", 10), ("hora", 8), ("usuario", 8), ("ip", 13), ("origen", 6), ("operacion", 9),
                    ("modulo.tabla", 26), ("reg", 4), ("accion_realizada", 72)], movimientos)
    imprimir_tabla(f"auditoria.log_errores: {len(errores)} filas nuevas",
                   [("id", 4), ("fecha", 10), ("hora", 8), ("usuario", 8), ("ip", 13), ("operacion", 9),
                    ("modulo.tabla", 22), ("codigo", 22), ("http", 4), ("accion_intentada", 34), ("mensaje_error", 60)],
                   errores)

    print("\n" + "=" * 100)
    verificar(len(movimientos) > 0 and len(errores) >= 7, "Ambas tablas de auditoría recibieron registros nuevos desde la web")
    exitos = sum(1 for ok, _ in VERIFICACIONES if ok)
    print(f"\nRESULTADO: {exitos}/{len(VERIFICACIONES)} verificaciones correctas")
    return 0 if exitos == len(VERIFICACIONES) else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
