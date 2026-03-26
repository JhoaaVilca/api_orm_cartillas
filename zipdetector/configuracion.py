"""Rutas y ajustes globales del proyecto."""

from pathlib import Path

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent

RUTA_PLANTILLAS = RAIZ_PROYECTO / "plantillas"

EXTENSIONES_IMAGEN = (".png", ".jpg", ".jpeg")
NOMBRE_PLANTILLA = "template.json"

MAX_IMAGEN_BYTES = 15 * 1024 * 1024  # 15 MB
