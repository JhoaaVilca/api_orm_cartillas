"""Fixtures compartidos para la suite de tests de la API."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from zipdetector.api.app import app
from zipdetector.configuracion import RUTA_PLANTILLAS


@pytest.fixture(scope="session")
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="session")
def imagen_cartilla30() -> bytes:
    """Bytes de la imagen de referencia de cartilla30."""
    ruta = RUTA_PLANTILLAS / "cartilla30" / "cartilla_referencia.png"
    if not ruta.is_file():
        pytest.skip(f"Imagen de referencia no encontrada: {ruta}")
    return ruta.read_bytes()


@pytest.fixture(scope="session")
def nombre_imagen() -> str:
    return "cartilla_referencia.png"


@pytest.fixture()
def clave_ejemplo_30() -> dict[str, str]:
    """Clave de ejemplo para 30 preguntas (todas 'A')."""
    return {str(i): "A" for i in range(1, 31)}


@pytest.fixture()
def imagen_vacia() -> bytes:
    return b""


@pytest.fixture()
def imagen_txt_falsa() -> tuple[bytes, str]:
    """Archivo .txt disfrazado para probar validacion de formato."""
    return b"esto no es una imagen", "trampa.txt"
