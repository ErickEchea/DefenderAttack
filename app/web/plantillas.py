"""Motor de plantillas Jinja2, filtros de formato y utilidades comunes de las pantallas."""
import math
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from fastapi import Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.web.sesion import PERMISOS, obtener_flashes, token_csrf

CARPETA = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(CARPETA / "templates"))


def _dinero(valor) -> str:
    if valor is None or valor == "":
        return ""
    return f"$ {Decimal(str(valor)):,.2f}"


def _fecha(valor, formato: str = "%d/%m/%Y %H:%M") -> str:
    if valor is None or valor == "":
        return ""
    if isinstance(valor, (datetime, date)):
        return valor.strftime(formato if isinstance(valor, datetime) else "%d/%m/%Y")
    return str(valor)


def _url_pagina(request: Request, pagina: int) -> str:
    return str(request.url.include_query_params(pagina=pagina))


def _csp_nonce(request: Request) -> str:
    """Nonce de la Content-Security-Policy de este request (lo genera el middleware de app.main)."""
    return getattr(request.state, "csp_nonce", "")


templates.env.filters["dinero"] = _dinero
templates.env.filters["fecha"] = _fecha
templates.env.globals.update(csrf_token=token_csrf, flashes=obtener_flashes, url_pagina=_url_pagina,
                             csp_nonce=_csp_nonce)


class Paginacion:
    def __init__(self, pagina: int, total: int, por_pagina: int = 15):
        self.por_pagina = por_pagina
        self.total = total
        self.paginas = max(1, math.ceil(total / por_pagina))
        self.pagina = min(max(1, pagina), self.paginas)
        self.desplazamiento = (self.pagina - 1) * por_pagina
        self.desde = self.desplazamiento + 1 if total else 0
        self.hasta = min(self.desplazamiento + por_pagina, total)

    def ventana(self, radio: int = 2) -> list[int]:
        return list(range(max(1, self.pagina - radio), min(self.paginas, self.pagina + radio) + 1))


def render(request: Request, plantilla: str, contexto: dict | None = None, status_code: int = 200):
    datos = {
        "yo": getattr(request.state, "usuario", None),
        "ruta": request.url.path,
        "permisos": PERMISOS,
        **(contexto or {}),
    }
    return templates.TemplateResponse(request, plantilla, datos, status_code=status_code)


def redirigir(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


def entero(valor, defecto: int | None = None) -> int | None:
    try:
        return int(valor)
    except (TypeError, ValueError):
        return defecto
