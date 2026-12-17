"""Recursos del módulo catálogo (CRUD genérico auditado)."""
from app.core.crud import Recurso
from app.modulos.catalogo.modelos import Categoria, Marca, Producto

RECURSO_CATEGORIAS = Recurso(Categoria, "catalogo", "categorias", "categoría", "categorías", ("nombre",))
RECURSO_MARCAS = Recurso(Marca, "catalogo", "marcas", "marca", "marcas", ("nombre",))
RECURSO_PRODUCTOS = Recurso(Producto, "catalogo", "productos", "producto", "productos", ("codigo", "nombre"))
