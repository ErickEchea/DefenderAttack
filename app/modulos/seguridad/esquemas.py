from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.core.esquemas import EsquemaEntrada, EsquemaSalida


class RolCrear(EsquemaEntrada):
    nombre: str = Field(max_length=50, examples=["SUPERVISOR"])
    descripcion: str | None = Field(None, max_length=255)
    activo: bool = True


class RolActualizar(EsquemaEntrada):
    nombre: str | None = Field(None, max_length=50)
    descripcion: str | None = Field(None, max_length=255)
    activo: bool | None = None


class RolSalida(EsquemaSalida):
    id: int
    nombre: str
    descripcion: str | None
    activo: bool
    creado_en: datetime


class UsuarioCrear(EsquemaEntrada):
    nombre_usuario: str = Field(max_length=50, examples=["pvaldez"])
    nombre_completo: str = Field(max_length=150)
    correo: EmailStr
    contrasena: str = Field(min_length=8, max_length=72)
    activo: bool = True


class UsuarioActualizar(EsquemaEntrada):
    nombre_completo: str | None = Field(None, max_length=150)
    correo: EmailStr | None = None
    contrasena: str | None = Field(None, min_length=8, max_length=72)
    activo: bool | None = None


class UsuarioSalida(EsquemaSalida):
    id: int
    nombre_usuario: str
    nombre_completo: str
    correo: str
    activo: bool
    ultimo_acceso: datetime | None
    creado_en: datetime
    actualizado_en: datetime | None


class LoginEntrada(EsquemaEntrada):
    nombre_usuario: str = Field(examples=["admin"])
    contrasena: str = Field(examples=["Admin123!"])


class LoginSalida(BaseModel):
    token: str
    tipo_token: str = "bearer"
    expira_en: datetime
    usuario: str
    roles: list[str]
