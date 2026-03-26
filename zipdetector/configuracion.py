"""Rutas y ajustes globales del proyecto."""

from pathlib import Path

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent

RUTA_PLANTILLAS = RAIZ_PROYECTO / "plantillas"

RUTA_UPLOADS = RAIZ_PROYECTO / "uploads"
RUTA_UPLOADS_TOOLS = RUTA_UPLOADS / "tools"
RUTA_UPLOADS_DEBUG = RUTA_UPLOADS / "debug"

EXTENSIONES_IMAGEN = (".png", ".jpg", ".jpeg")
NOMBRE_PLANTILLA = "template.json"

MAX_IMAGEN_BYTES = 15 * 1024 * 1024  # 15 MB
