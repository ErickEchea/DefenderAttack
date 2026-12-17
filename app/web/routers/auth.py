"""Login y logout de la aplicación web (auditados como LOGIN / LOGOUT)."""
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from app.core.errores import mensaje_de
from app.database import obtener_db
from app.modulos.seguridad import servicio
from app.web.plantillas import redirigir, render
from app.web.sesion import contexto_web, flash, formulario, token_csrf

router = APIRouter(include_in_schema=False)


def _destino_seguro(siguiente: str | None) -> str:
    """Evita redirecciones abiertas: solo rutas locales."""
    if siguiente and siguiente.startswith("/") and not siguiente.startswith("//") and not urlparse(siguiente).netloc:
        return siguiente
    return "/"


@router.get("/login")
def pantalla_login(request: Request, siguiente: str | None = None):
    if request.session.get("token"):
        return redirigir("/")
    token_csrf(request)
    return render(request, "login.html", {"siguiente": siguiente or "", "nombre_usuario": ""})


@router.post("/login")
def iniciar_sesion(request: Request, form: FormData = Depends(formulario), db: Session = Depends(obtener_db)):
    nombre_usuario = (form.get("nombre_usuario") or "").strip()
    contrasena = form.get("contrasena") or ""
    siguiente = form.get("siguiente") or ""
    ctx = contexto_web(request, db)
    try:
        sesion, usuario, roles = servicio.iniciar_sesion(db, ctx, nombre_usuario, contrasena)
    except HTTPException as exc:
        return render(request, "login.html", {"error": mensaje_de(exc), "nombre_usuario": nombre_usuario,
                                              "siguiente": siguiente}, status_code=exc.status_code)
    request.session.clear()   # nueva sesión: evita fijación de sesión
    request.session["token"] = sesion.token
    token_csrf(request)
    flash(request, f"Bienvenido, {usuario.nombre_completo}.")
    return redirigir(_destino_seguro(siguiente))


@router.post("/logout")
def cerrar_sesion(request: Request, form: FormData = Depends(formulario), db: Session = Depends(obtener_db)):
    token = request.session.get("token")
    try:
        servicio.cerrar_sesion(db, contexto_web(request, db), token)
    except HTTPException:
        pass   # la sesión ya estaba cerrada o vencida; el intento quedó en log_errores
    request.session.clear()
    token_csrf(request)
    flash(request, "Sesión cerrada correctamente.", "info")
    return redirigir("/login")
