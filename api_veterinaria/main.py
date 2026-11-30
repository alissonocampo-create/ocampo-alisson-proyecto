from contextlib import asynccontextmanager
import hashlib
import logging
import sqlite3
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

import database
from database import initialize_database
from routers import (
    agenda,
    accesorios,
    alimentos,
    asistente,
    autenticacion,
    consultas,
    duenos,
    facturas,
    hospitalizaciones,
    modulos_clinica,
    mascotas,
    productos_veterinarios,
    reportes,
    respaldos,
    tratamientos,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_IMAGE_SIZE = 5 * 1024 * 1024
logger = logging.getLogger(__name__)
IMAGE_FORMATS = {
    "image/jpeg": (".jpg", lambda content: content.startswith(b"\xff\xd8\xff")),
    "image/png": (".png", lambda content: content.startswith(b"\x89PNG\r\n\x1a\n")),
    "image/webp": (
        ".webp",
        lambda content: content.startswith(b"RIFF") and content[8:12] == b"WEBP",
    ),
}


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    initialize_database()
    yield


app = FastAPI(
    title="API de Clínica Veterinaria",
    description="Gestión de dueños y mascotas de una clínica veterinaria.",
    version="0.1.0",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class AutenticacionMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path
        if (
            path == "/"
            or path == "/favicon.ico"
            or path.startswith("/static/")
            or path in {"/docs", "/openapi.json", "/redoc", "/docs/oauth2-redirect"}
            or path == "/auth/login"
            or request.method == "OPTIONS"
        ):
            return await call_next(request)

        token = request.cookies.get(autenticacion.SESSION_COOKIE)
        if not token:
            return JSONResponse(
                status_code=401,
                content={"detail": "Inicia sesión para continuar."},
            )

        token_hash = hashlib.sha256(token.encode("ascii", errors="ignore")).hexdigest()
        connection = sqlite3.connect(database.DATABASE_PATH, timeout=5)
        connection.row_factory = sqlite3.Row
        try:
            user = connection.execute(
                """
                SELECT u.id, u.nombre_usuario, u.nombre_completo, u.rol
                FROM sesiones s
                JOIN usuarios u ON u.id = s.usuario_id
                WHERE s.token_hash = ? AND s.expira_en > ? AND u.activo = 1
                """,
                (token_hash, datetime.now(timezone.utc).isoformat()),
            ).fetchone()
        finally:
            connection.close()

        if user is None:
            return JSONResponse(
                status_code=401,
                content={"detail": "La sesión venció. Inicia sesión nuevamente."},
            )
        current_user = dict(user)
        request.state.user = current_user
        method = request.method
        role = current_user["rol"]
        if role != "administrador":
            if role == "veterinario" and (
                path.rstrip("/") == "/facturas"
                or path.startswith("/facturas/")
                or (
                    path == "/reportes/descargar"
                    and request.query_params.get("tipo") == "cobros"
                )
            ):
                return JSONResponse(
                    status_code=403,
                    content={
                        "detail": (
                            "Los cobros y datos financieros están disponibles "
                            "para recepción y administración."
                        )
                    },
                )
            if path.startswith(("/gastos-clinica/", "/auditoria/")):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Esta acción requiere permisos de administración."},
                )
            if role == "recepcion" and path.startswith("/consultas/"):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "El historial clínico requiere perfil veterinario."},
                )
            if role == "recepcion" and path.startswith("/hospitalizaciones/"):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "La hospitalización requiere perfil veterinario."},
                )
            if role == "recepcion" and path.startswith(
                ("/laboratorio/", "/procedimientos/")
            ):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Este registro clínico requiere perfil veterinario."},
                )
            if path.startswith(("/auth/usuarios", "/respaldos")):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Esta acción requiere permisos de administración."},
                )
            if method not in {"GET", "HEAD"}:
                allowed = path.startswith(("/auth/password", "/auth/logout"))
                if role == "recepcion":
                    allowed = allowed or (
                        method in {"POST", "PUT"}
                        and path.startswith(
                            (
                                "/duenos/",
                                "/mascotas/",
                                "/citas/",
                                "/facturas/",
                                "/imagenes/",
                            )
                        )
                    )
                elif role == "veterinario":
                    allowed = allowed or path.startswith(
                        (
                            "/duenos/",
                            "/mascotas/",
                            "/citas/",
                            "/vacunas/",
                            "/tratamientos/",
                            "/consultas/",
                            "/hospitalizaciones/",
                            "/laboratorio/",
                            "/procedimientos/",
                            "/imagenes/",
                        )
                    )
                if not allowed:
                    return JSONResponse(
                        status_code=403,
                        content={"detail": "Tu perfil no tiene permiso para esta acción."},
                    )
        response = await call_next(request)
        if method in {"POST", "PUT", "PATCH", "DELETE"} and response.status_code < 400:
            audit_connection = sqlite3.connect(database.DATABASE_PATH, timeout=5)
            try:
                audit_connection.execute(
                    """
                    INSERT INTO auditoria (usuario_id, metodo, ruta, estado_http)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        current_user["id"],
                        method,
                        path[:500],
                        response.status_code,
                    )
                )
            except sqlite3.Error:
                logger.exception("No se pudo guardar el evento de auditoría.")
            finally:
                audit_connection.close()
        return response


app.add_middleware(AutenticacionMiddleware)


def mensaje_validacion_espanol(error: dict[str, object]) -> str:
    ubicacion = error.get("loc", ())
    partes = [
        str(parte)
        for parte in ubicacion
        if parte not in {"body", "query", "path", "header", "cookie"}
    ]
    campo = partes[-1].replace("_", " ") if partes else "solicitud"
    tipo = str(error.get("type", ""))
    contexto = error.get("ctx")
    contexto = contexto if isinstance(contexto, dict) else {}

    if tipo == "missing":
        return f"Falta completar el campo {campo}."
    if tipo in {"string_type", "string_sub_type", "string_parsing"}:
        return f"El campo {campo} debe ser texto."
    if tipo == "string_pattern_mismatch":
        return f"El campo {campo} no cumple el formato requerido."
    if tipo in {"int_type", "int_parsing"}:
        return f"El campo {campo} debe ser un n\u00famero entero."
    if tipo in {"float_type", "float_parsing", "decimal_parsing"}:
        return f"El campo {campo} debe ser un n\u00famero v\u00e1lido."
    if tipo in {"date_type", "date_parsing", "date_from_datetime_parsing"}:
        return f"El campo {campo} debe tener una fecha v\u00e1lida (AAAA-MM-DD)."
    if tipo in {"datetime_type", "datetime_parsing"}:
        return f"El campo {campo} debe tener una fecha y hora v\u00e1lidas."
    if tipo in {"literal_error", "enum"}:
        return f"El valor de {campo} no es una opci\u00f3n v\u00e1lida."
    if tipo in {"greater_than", "greater_than_equal", "less_than", "less_than_equal"}:
        limite = contexto.get("gt", contexto.get("ge", contexto.get("lt", contexto.get("le"))))
        if tipo == "greater_than":
            regla = f"debe ser mayor que {limite}"
        elif tipo == "greater_than_equal":
            regla = f"debe ser como m\u00ednimo {limite}"
        elif tipo == "less_than":
            regla = f"debe ser menor que {limite}"
        else:
            regla = f"no debe superar {limite}"
        return f"El campo {campo} {regla}."
    if tipo in {"string_too_short", "string_too_long"}:
        longitud = contexto.get("min_length", contexto.get("max_length"))
        regla = "tener al menos" if tipo == "string_too_short" else "tener como m\u00e1ximo"
        return f"El campo {campo} debe {regla} {longitud} caracteres."
    if tipo == "value_error":
        causa = contexto.get("error")
        mensaje = str(causa) if causa is not None else ""
        if mensaje and not mensaje.lower().startswith("value error"):
            return mensaje
    return f"El valor del campo {campo} no es v\u00e1lido."


def corregir_mojibake(mensaje: str) -> str:
    if not any(marca in mensaje for marca in ("\u00c3", "\u00c2")):
        return mensaje
    try:
        return mensaje.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return mensaje


@app.exception_handler(RequestValidationError)
async def manejar_error_de_validacion(
    _: Request,
    exception: RequestValidationError,
) -> JSONResponse:
    errores = [
        {
            "loc": error.get("loc", ()),
            "msg": corregir_mojibake(mensaje_validacion_espanol(error)),
            "type": error.get("type", "value_error"),
        }
        for error in exception.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errores})


@app.exception_handler(sqlite3.IntegrityError)
async def manejar_conflicto_de_integridad(
    _: Request,
    exception: sqlite3.IntegrityError,
) -> JSONResponse:
    return JSONResponse(
        status_code=409,
        content={
            "detail": (
                "La operación no se pudo completar porque viola una regla "
                "de integridad de la base de datos."
            )
        },
    )


@app.get("/", tags=["Inicio"])
def inicio() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/favicon.ico", include_in_schema=False, tags=["Inicio"])
def favicon() -> FileResponse:
    return FileResponse(STATIC_DIR / "favicon.ico", media_type="image/x-icon")


@app.post("/imagenes/", tags=["Imágenes"])
async def subir_imagen(request: Request) -> dict[str, str]:
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip()
    image_format = IMAGE_FORMATS.get(content_type)
    if image_format is None:
        return JSONResponse(
            status_code=415,
            content={"detail": "Usa una imagen JPG, PNG o WebP."},
        )

    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            declared_size = int(content_length)
        except ValueError as error:
            raise HTTPException(
                status_code=400,
                detail="La longitud del archivo no es válida.",
            ) from error
        if declared_size < 0:
            raise HTTPException(
                status_code=400,
                detail="La longitud del archivo no es válida.",
            )
        if declared_size > MAX_IMAGE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="La imagen no puede superar los 5 MB.",
            )

    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > MAX_IMAGE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="La imagen no puede superar los 5 MB.",
            )
        content.extend(chunk)

    extension, matches_signature = image_format
    if not matches_signature(content):
        raise HTTPException(
            status_code=415,
            detail="El archivo no coincide con el formato de imagen.",
        )

    filename = f"{uuid.uuid4().hex}{extension}"
    upload_directory = STATIC_DIR / "images" / "uploads"
    upload_directory.mkdir(parents=True, exist_ok=True)
    (upload_directory / filename).write_bytes(content)
    return {"imagen_url": f"/static/images/uploads/{filename}"}


app.include_router(duenos.router)
app.include_router(mascotas.router)
app.include_router(accesorios.router)
app.include_router(alimentos.router)
app.include_router(productos_veterinarios.router)
app.include_router(tratamientos.router)
app.include_router(asistente.router)
app.include_router(agenda.router)
app.include_router(autenticacion.router)
app.include_router(consultas.router)
app.include_router(facturas.router)
app.include_router(hospitalizaciones.router)
app.include_router(modulos_clinica.router)
app.include_router(reportes.router)
app.include_router(respaldos.router)
