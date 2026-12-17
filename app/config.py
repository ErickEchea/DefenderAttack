"""Configuración leída desde el archivo .env (nunca credenciales fijas en el código)."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def _requerida(nombre: str) -> str:
    valor = os.getenv(nombre)
    if not valor:
        raise RuntimeError(
            f"Falta la variable de entorno {nombre}. Copie .env.example como .env y complétela.")
    return valor


def _lista_csv(nombre: str, defecto: str) -> tuple[str, ...]:
    bruto = os.getenv(nombre, defecto)
    return tuple(item.strip().rstrip("/").lower() for item in bruto.split(",") if item.strip())


@dataclass(frozen=True)
class Config:
    db_host: str = os.getenv("DB_HOST", "localhost")
    db_puerto: int = int(os.getenv("DB_PUERTO", "5432"))
    db_usuario: str = _requerida("DB_USUARIO")
    db_contrasena: str = _requerida("DB_CONTRASENA")
    db_nombre: str = os.getenv("DB_NOMBRE", "tiendasys")
    api_host: str = os.getenv("API_HOST", "127.0.0.1")
    api_puerto: int = int(os.getenv("API_PUERTO", "8000"))
    api_url: str = os.getenv("API_URL", "http://127.0.0.1:8000")
    sesion_horas: int = int(os.getenv("SESION_HORAS", "8"))
    # Solo para pruebas: aceptar el header X-Usuario como identificación del usuario
    permitir_x_usuario: bool = os.getenv(
        "PERMITIR_X_USUARIO", "false").lower() in ("1", "true", "si", "yes")
    # HTTPS: activa la cookie Secure (https_only) en la sesión web
    usar_https: bool = os.getenv(
        "USAR_HTTPS", "false").lower() in ("1", "true", "si", "yes")
    # Documentación Swagger/ReDoc: desactivar fuera de desarrollo
    mostrar_docs: bool = os.getenv(
        "MOSTRAR_DOCS", "false").lower() in ("1", "true", "si", "yes")
    # Orígenes confiables para validación anti-CSRF (Origin / Referer)
    csrf_origenes_confiables: tuple[str, ...] = _lista_csv(
        "CSRF_ORIGENES_CONFIABLES",
        "http://127.0.0.1:8000,http://localhost:8000,https://127.0.0.1:8000,https://localhost:8000",
    )
    # Lista blanca de IP/CIDR autorizadas para rutas administrativas (seguridad y auditoría)
    admin_ips_permitidas: tuple[str, ...] = _lista_csv(
        "ADMIN_IPS_PERMITIDAS", "127.0.0.1,::1")
    # Clave para firmar la cookie de sesión de la aplicación web
    secret_key: str = os.getenv("SECRET_KEY") or ""
    # Clave AES-256 (base64) para cifrar datos sensibles de clientes y proveedores
    clave_cifrado: str = _requerida("CLAVE_CIFRADO")

    @property
    def url_sqlalchemy(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.db_usuario,
            password=self.db_contrasena,
            host=self.db_host,
            port=self.db_puerto,
            database=self.db_nombre,
        )


config = Config()

if not config.secret_key:
    import secrets
    import warnings

    warnings.warn("SECRET_KEY no está definida en .env: se usa una clave temporal (las sesiones web se "
                  "invalidarán al reiniciar el servidor).", stacklevel=1)
    object.__setattr__(config, "secret_key", secrets.token_urlsafe(48))
