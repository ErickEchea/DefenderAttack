"""Cifrado de doble vía (AES-256-GCM) para datos personales sensibles.

- Algoritmo: AES con clave de 256 bits en modo GCM (cifrado autenticado, recomendado
  por NIST SP 800-38D). Además de ocultar el dato, GCM detecta si el texto cifrado
  fue alterado en la base de datos.
- Cada valor usa un nonce aleatorio de 96 bits, así el mismo correo cifrado dos veces
  produce textos distintos (no se puede deducir que dos clientes comparten un dato).
- Formato guardado en la BD:  aes256gcm:<base64(nonce + texto cifrado + etiqueta)>
- La clave se lee de CLAVE_CIFRADO en .env (nunca está en el código ni en la BD).

`TextoCifrado` es un tipo de columna de SQLAlchemy: cifra al hacer INSERT/UPDATE y
descifra al leer, así el resto del sistema trabaja con el texto plano sin cambios.
"""
import base64
import binascii
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from app.config import config

PREFIJO = "aes256gcm:"
_TAMANO_NONCE = 12   # 96 bits, el tamaño recomendado para GCM


def _cargar_clave(valor: str) -> AESGCM:
    try:
        clave = base64.urlsafe_b64decode(valor)
    except (binascii.Error, ValueError) as exc:
        raise RuntimeError("CLAVE_CIFRADO no es base64 válido") from exc
    if len(clave) != 32:
        raise RuntimeError("CLAVE_CIFRADO debe tener 32 bytes (AES-256)")
    return AESGCM(clave)


_aes = _cargar_clave(config.clave_cifrado)


def esta_cifrado(valor: str | None) -> bool:
    return valor is not None and valor.startswith(PREFIJO)


def cifrar(texto: str | None) -> str | None:
    if texto is None or esta_cifrado(texto):
        return texto
    nonce = os.urandom(_TAMANO_NONCE)
    cifrado = _aes.encrypt(nonce, texto.encode("utf-8"), None)
    return PREFIJO + base64.b64encode(nonce + cifrado).decode("ascii")


def descifrar(valor: str | None) -> str | None:
    # Datos anteriores a la migración (texto plano) se devuelven tal cual
    if not esta_cifrado(valor):
        return valor
    crudo = base64.b64decode(valor[len(PREFIJO):])
    return _aes.decrypt(crudo[:_TAMANO_NONCE], crudo[_TAMANO_NONCE:], None).decode("utf-8")


class TextoCifrado(TypeDecorator):
    """Columna de texto que se guarda cifrada con AES-256-GCM."""
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return cifrar(value)

    def process_result_value(self, value, dialect):
        return descifrar(value)
