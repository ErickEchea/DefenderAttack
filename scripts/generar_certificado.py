"""Genera un certificado autofirmado para HTTPS local (certs/cert.pem y certs/key.pem)."""
import datetime
import ipaddress
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

carpeta = Path(__file__).resolve().parent.parent / "certs"
carpeta.mkdir(exist_ok=True)

clave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
nombre = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
ahora = datetime.datetime.now(datetime.timezone.utc)
certificado = (
    x509.CertificateBuilder()
    .subject_name(nombre).issuer_name(nombre)
    .public_key(clave.public_key())
    .serial_number(x509.random_serial_number())
    .not_valid_before(ahora)
    .not_valid_after(ahora + datetime.timedelta(days=365))
    .add_extension(x509.SubjectAlternativeName([
        x509.DNSName("localhost"),
        x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
    ]), critical=False)
    .sign(clave, hashes.SHA256())
)

(carpeta / "key.pem").write_bytes(clave.private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
(carpeta / "cert.pem").write_bytes(certificado.public_bytes(serialization.Encoding.PEM))
print(f"Certificado generado en {carpeta}")
