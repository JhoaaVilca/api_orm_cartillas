"""Fixtures compartidos para la suite de tests de la API."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from zipdetector.api.app import app
from zipdetector.configuracion import RUTA_PLANTILLAS, RUTA_UPLOADS_DEBUG


def _buscar_imagen_referencia(carpeta: Path) -> Path | None:
    candidatos = [
        "cartilla_referencia.png",
        "cartilla_referencia.jpg",
    ]
    for nombre in candidatos:
        ruta = carpeta / nombre
        if ruta.is_file():
            return ruta
    for ext in (".jpg", ".jpeg", ".png"):
        for archivo in sorted(carpeta.iterdir()):
            if archivo.suffix.lower() == ext and archivo.is_file():
                return archivo
    return None


@pytest.fixture(scope="session")
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="session")
def imagen_cartilla30() -> bytes:
    carpeta = RUTA_PLANTILLAS / "cartilla30"
    ruta = _buscar_imagen_referencia(carpeta)
    if ruta is None:
        pytest.skip(f"Imagen de referencia no encontrada en: {carpeta}")
    return ruta.read_bytes()


@pytest.fixture(scope="session")
def nombre_imagen_30() -> str:
    carpeta = RUTA_PLANTILLAS / "cartilla30"
    ruta = _buscar_imagen_referencia(carpeta)
    return ruta.name if ruta else "cartilla_referencia.png"


@pytest.fixture(scope="session")
def nombre_imagen() -> str:
    carpeta = RUTA_PLANTILLAS / "cartilla30"
    ruta = _buscar_imagen_referencia(carpeta)
    return ruta.name if ruta else "cartilla_referencia.png"


@pytest.fixture(scope="session")
def imagen_cartilla100() -> bytes:
    carpeta = RUTA_PLANTILLAS / "cartilla100"
    ruta = _buscar_imagen_referencia(carpeta)
    if ruta is None:
        pytest.skip(f"Imagen de referencia no encontrada en: {carpeta}")
    return ruta.read_bytes()


@pytest.fixture(scope="session")
def nombre_imagen_100() -> str:
    carpeta = RUTA_PLANTILLAS / "cartilla100"
    ruta = _buscar_imagen_referencia(carpeta)
    return ruta.name if ruta else "cartilla_referencia.png"


@pytest.fixture()
def clave_ejemplo_30() -> dict[str, str]:
    return {str(i): "A" for i in range(1, 31)}


@pytest.fixture()
def clave_ejemplo_100() -> dict[str, str]:
    return {str(i): "A" for i in range(1, 101)}


@pytest.fixture()
def limpiar_debug():
    """Limpia uploads/debug/ despues de cada test que lo use."""
    yield
    if RUTA_UPLOADS_DEBUG.is_dir():
        shutil.rmtree(RUTA_UPLOADS_DEBUG, ignore_errors=True)


@pytest.fixture(scope="session")
def imagen_pequena_omr() -> bytes:
    """PNG pequeno para probar modelos 100 preguntas sin subir escaneos pesados."""
    p = Path(__file__).resolve().parent / "solo-pruebas" / "1.png"
    if not p.is_file():
        pytest.skip(f"No existe {p}")
    return p.read_bytes()


@pytest.fixture()
def imagen_vacia() -> bytes:
    return b""


@pytest.fixture()
def imagen_txt_falsa() -> tuple[bytes, str]:
    return b"esto no es una imagen", "trampa.txt"
