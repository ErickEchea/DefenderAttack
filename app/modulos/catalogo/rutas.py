from fastapi import APIRouter

from app.core.crud import registrar_crud
from app.modulos.catalogo.esquemas import (
    CategoriaActualizar, CategoriaCrear, CategoriaSalida, MarcaActualizar, MarcaCrear, MarcaSalida,
    ProductoActualizar, ProductoCrear, ProductoSalida,
)
from app.modulos.catalogo.servicio import RECURSO_CATEGORIAS, RECURSO_MARCAS, RECURSO_PRODUCTOS

router = APIRouter(prefix="/catalogo", tags=["Catálogo"])

registrar_crud(router, ruta="/categorias", recurso=RECURSO_CATEGORIAS, esquema_crear=CategoriaCrear,
               esquema_actualizar=CategoriaActualizar, esquema_salida=CategoriaSalida)
registrar_crud(router, ruta="/marcas", recurso=RECURSO_MARCAS, esquema_crear=MarcaCrear,
               esquema_actualizar=MarcaActualizar, esquema_salida=MarcaSalida)
registrar_crud(router, ruta="/productos", recurso=RECURSO_PRODUCTOS, esquema_crear=ProductoCrear,
               esquema_actualizar=ProductoActualizar, esquema_salida=ProductoSalida)
