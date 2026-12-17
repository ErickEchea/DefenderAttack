"""Verificación integral de los controles de Erick: anti-CSRF (API/web/frontend) y lista blanca de IP.

Ejecuta pruebas en proceso con `TestClient` (sin requerir levantar servidor aparte):
  1. Anti-CSRF en la API: rechazo por Origin/Referer/Sec-Fetch-Site externos, rechazo con sesión sin token,
     emisión de token en GET /api/seguridad/csrf-token y aceptación con cabecera X-CSRF-Token válida.
  2. Anti-CSRF en la web y frontend: <meta name="csrf-token">, sincronización de cookie tiendasys_csrf,
     rechazo de formulario externo (cross-origin) y rechazo de token inválido en formulario.
  3. Lista blanca de IP administrativa: permite 127.0.0.1 / ::1 en rutas de seguridad y auditoría,
     bloquea IPs no autorizadas (403 IP_NO_AUTORIZADA), ignora falsificación de X-Forwarded-For: 127.0.0.1
     y permite rutas no administrativas (login, catálogo, salud) desde otras IPs.
  4. Auditoría: verifica que los rechazos CSRF_INVALIDO e IP_NO_AUTORIZADA queden en auditoria.log_errores.

Uso:
    python scripts/probar_csrf_lista_ip.py
"""
import random
import re
import sys
import warnings
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))

warnings.filterwarnings("ignore", message=".*httpx.*")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from probar_auditoria import VERIFICACIONES, bd, valor, verificar  # noqa: E402


def ultimo_error(codigo: str) -> tuple | None:
    with bd() as c:
        return c.execute(
            "SELECT id, host(ip_origen), codigo_error, codigo_http, endpoint, datos_entrada "
            "FROM auditoria.log_errores WHERE codigo_error = %s ORDER BY id DESC LIMIT 1",
            (codigo,),
        ).fetchone()


def main() -> int:
    print("=" * 90)
    print("1) PROTECCIÓN ANTI-CSRF (API, WEB Y FRONTEND)")
    print("=" * 90)

    local = TestClient(app, client=("127.0.0.1", 50000))

    # 1.1 Ataque CSRF a la API con Origin/Referer externos (mismo vector que pentest/ataques.py)
    r = local.post(
        "/api/seguridad/roles",
        headers={
            "X-Usuario": "admin",
            "Origin": "http://attacker.example",
            "Referer": "http://attacker.example/falso.html",
        },
        json={"nombre": "CSRF_BLOQUEADO", "descripcion": "no debe crearse"},
    )
    verificar(
        r.status_code == 403 and r.json().get("detail", {}).get("codigo") == "CSRF_INVALIDO",
        f"API rechaza POST con Origin/Referer externos (HTTP {r.status_code}, CSRF_INVALIDO)",
    )
    err_csrf = ultimo_error("CSRF_INVALIDO")
    verificar(
        err_csrf is not None and err_csrf[4] == "/api/seguridad/roles",
        f"Rechazo CSRF en API auditado en log_errores #{err_csrf[0] if err_csrf else None}",
    )

    # 1.2 Ataque con Sec-Fetch-Site: cross-site
    r = local.post(
        "/api/seguridad/roles",
        headers={"X-Usuario": "admin", "Sec-Fetch-Site": "cross-site"},
        json={"nombre": "CSRF_FETCH_SITE", "descripcion": "no debe crearse"},
    )
    verificar(r.status_code == 403, f"API rechaza Sec-Fetch-Site: cross-site (HTTP {r.status_code})")

    # 1.3 Emisión de token desde /api/seguridad/csrf-token y cookie tiendasys_csrf
    r_tok = local.get("/api/seguridad/csrf-token")
    token_api = r_tok.json().get("csrf_token") if r_tok.status_code == 200 else ""
    verificar(
        r_tok.status_code == 200 and len(token_api) >= 32 and local.cookies.get("tiendasys_csrf") == token_api,
        "GET /api/seguridad/csrf-token emite token válido y sincroniza cookie tiendasys_csrf",
    )

    # 1.4 Petición API desde navegador (con cookies y Origin confiable) SIN cabecera X-CSRF-Token -> 403
    r = local.post(
        "/api/seguridad/roles",
        headers={"X-Usuario": "admin", "Origin": "http://127.0.0.1:8000"},
        json={"nombre": "CSRF_SIN_TOKEN", "descripcion": "no debe crearse"},
    )
    verificar(
        r.status_code == 403 and r.json().get("detail", {}).get("codigo") == "CSRF_INVALIDO",
        f"API rechaza petición con sesión/Origin sin X-CSRF-Token (HTTP {r.status_code})",
    )

    # 1.5 Petición API con X-CSRF-Token inválido -> 403
    r = local.post(
        "/api/seguridad/roles",
        headers={
            "X-Usuario": "admin",
            "Origin": "http://127.0.0.1:8000",
            "X-CSRF-Token": "token-manipulado",
        },
        json={"nombre": "CSRF_TOKEN_MALO", "descripcion": "no debe crearse"},
    )
    verificar(r.status_code == 403, f"API rechaza X-CSRF-Token inválido (HTTP {r.status_code})")

    # 1.6 Petición API legítima desde el frontend con Origin confiable + X-CSRF-Token válido -> 201 (y limpieza)
    sufijo = random.randint(1000, 9999)
    r = local.post(
        "/api/catalogo/categorias",
        headers={
            "X-Usuario": "admin",
            "Origin": "http://127.0.0.1:8000",
            "X-CSRF-Token": token_api,
        },
        json={"nombre": f"Prueba CSRF {sufijo}", "descripcion": "creado con token válido"},
    )
    verificar(r.status_code == 201, f"API acepta POST con Origin confiable + X-CSRF-Token válido (HTTP {r.status_code})")
    if r.status_code == 201:
        cat_id = r.json()["id"]
        r_del = local.delete(
            f"/api/catalogo/categorias/{cat_id}",
            headers={
                "X-Usuario": "admin",
                "Origin": "http://127.0.0.1:8000",
                "X-CSRF-Token": token_api,
            },
        )
        verificar(r_del.status_code == 200, "API acepta DELETE con X-CSRF-Token válido (limpieza)")

    # 1.7 Frontend HTML: <meta name="csrf-token"> y wrapper fetch en app.js
    web = TestClient(app, client=("127.0.0.1", 50000))
    r_login = web.get("/login")
    meta_match = re.search(r'<meta name="csrf-token" content="([^"]+)">', r_login.text)
    input_match = re.search(r'name="csrf_token" value="([^"]+)"', r_login.text)
    verificar(
        bool(meta_match and input_match and meta_match.group(1) == input_match.group(1)),
        "Frontend expone <meta name='csrf-token'> coincidente con el campo oculto del formulario",
    )
    r_js = web.get("/static/js/app.js")
    verificar(
        r_js.status_code == 200 and "X-CSRF-Token" in r_js.text and "TiendaSysCsrf" in r_js.text,
        "app.js inyecta automáticamente la cabecera X-CSRF-Token en peticiones mutadoras del mismo origen",
    )

    # 1.8 Formulario externo (mismo vector que pentest/csrf_externo.html desde puerto 9000) -> 403
    r_post_login = web.post(
        "/login",
        data={"nombre_usuario": "admin", "contrasena": "Admin123!", "csrf_token": input_match.group(1)},
        follow_redirects=False,
    )
    verificar(r_post_login.status_code == 303, "Login web de admin con token CSRF válido")
    r_ext = web.post(
        "/catalogo/categorias/nuevo",
        headers={"Origin": "http://127.0.0.1:9000", "Referer": "http://127.0.0.1:9000/csrf_externo.html"},
        data={"nombre": "HACKED_POR_CSRF", "descripcion": "creado sin consentimiento"},
        follow_redirects=False,
    )
    verificar(
        r_ext.status_code == 403 and "403 Acceso denegado" in r_ext.text,
        f"Web rechaza formulario externo desde :9000 (HTTP {r_ext.status_code})",
    )
    verificar(
        valor("SELECT count(*) FROM catalogo.categorias WHERE nombre = 'HACKED_POR_CSRF'") == 0,
        "La categoría del ataque CSRF externo NO fue creada en PostgreSQL",
    )

    print("\n" + "=" * 90)
    print("2) LISTA BLANCA DE IP PARA RUTAS ADMINISTRATIVAS (request.client.host)")
    print("=" * 90)

    # 2.1 IP autorizada (127.0.0.1 y ::1) accede a rutas administrativas API y Web
    r_admin_api = local.get("/api/auditoria/resumen", headers={"X-Usuario": "admin"})
    verificar(r_admin_api.status_code == 200, f"IP 127.0.0.1 permitida en /api/auditoria/resumen (HTTP {r_admin_api.status_code})")

    ipv6_local = TestClient(app, client=("::1", 50000))
    r_ipv6 = ipv6_local.get("/api/seguridad/roles", headers={"X-Usuario": "admin"})
    verificar(r_ipv6.status_code == 200, f"IP ::1 permitida en /api/seguridad/roles (HTTP {r_ipv6.status_code})")

    r_admin_web = web.get("/seguridad/usuarios")
    verificar(r_admin_web.status_code == 200, f"IP 127.0.0.1 permitida en /seguridad/usuarios (HTTP {r_admin_web.status_code})")

    # 2.2 IP NO autorizada (203.0.113.50) bloqueada en rutas administrativas API y Web
    externo = TestClient(app, client=("203.0.113.50", 50000))
    for ruta in ("/api/seguridad/usuarios", "/api/seguridad/roles", "/api/auditoria/resumen",
                 "/seguridad/usuarios", "/auditoria/movimientos"):
        r_bloq = externo.get(ruta, headers={"X-Usuario": "admin"}, follow_redirects=False)
        verificar(
            r_bloq.status_code == 403,
            f"IP 203.0.113.50 bloqueada en {ruta} (HTTP {r_bloq.status_code})",
        )

    # 2.3 Falsificación de X-Forwarded-For: 127.0.0.1 desde IP externa -> DEBE seguir bloqueada
    r_spoof = externo.get(
        "/api/auditoria/movimientos",
        headers={"X-Usuario": "admin", "X-Forwarded-For": "127.0.0.1"},
    )
    verificar(
        r_spoof.status_code == 403 and r_spoof.json().get("detail", {}).get("codigo") == "IP_NO_AUTORIZADA",
        f"Falsificación X-Forwarded-For: 127.0.0.1 sigue bloqueada (HTTP {r_spoof.status_code}, IP_NO_AUTORIZADA)",
    )
    err_ip = ultimo_error("IP_NO_AUTORIZADA")
    verificar(
        err_ip is not None and err_ip[1] == "203.0.113.50" and (err_ip[5] or {}).get("x_forwarded_for") == "127.0.0.1",
        f"Intento de spoofing auditado en log_errores #{err_ip[0] if err_ip else None} con IP real {err_ip[1] if err_ip else None}",
    )

    # 2.4 Rutas NO administrativas siguen accesibles para clientes externos (salud, login, catálogo)
    verificar(externo.get("/api/salud").status_code == 200, "IP externa puede consultar /api/salud (no administrativa)")
    verificar(externo.get("/login").status_code == 200, "IP externa puede abrir /login (no administrativa)")
    verificar(
        externo.get("/api/catalogo/productos", headers={"X-Usuario": "jperez"}).status_code == 200,
        "IP externa puede consultar /api/catalogo/productos (no administrativa)",
    )

    # 2.5 Cabeceras de seguridad presentes incluso en respuestas 403
    verificar(
        r_spoof.headers.get("X-Content-Type-Options") == "nosniff"
        and "Referrer-Policy" in r_spoof.headers
        and "X-Id-Solicitud" in r_spoof.headers,
        "Las respuestas 403 conservan todas las cabeceras de seguridad y X-Id-Solicitud",
    )

    exitos = sum(1 for ok, _ in VERIFICACIONES if ok)
    print("\n" + "=" * 90)
    print(f"RESULTADO: {exitos}/{len(VERIFICACIONES)} verificaciones correctas")
    return 0 if exitos == len(VERIFICACIONES) else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
