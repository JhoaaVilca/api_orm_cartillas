"""Tests para autenticacion con API key y rate limiting."""

import json
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from zipdetector.api import middleware
from zipdetector.api.app import app


KEY_VALIDA = "test-key-valida"
KEY_INACTIVA = "test-key-inactiva"
KEY_LIMITADA = "test-key-limitada"

MOCK_KEYS = {
    KEY_VALIDA: {"nombre": "Test Valida", "limite_diario": 0, "activa": True},
    KEY_INACTIVA: {"nombre": "Test Inactiva", "limite_diario": 0, "activa": False},
    KEY_LIMITADA: {"nombre": "Test Limitada", "limite_diario": 3, "activa": True},
}


@pytest.fixture()
def client_con_auth():
    original_keys = middleware._api_keys.copy()
    original_contadores = middleware._contadores.copy()
    middleware._api_keys.update(MOCK_KEYS)
    yield TestClient(app)
    middleware._api_keys.clear()
    middleware._api_keys.update(original_keys)
    middleware._contadores.clear()
    middleware._contadores.update(original_contadores)


class TestSinApiKeys:

    def test_salud_sin_keys_es_publico(self, client: TestClient):
        resp = client.get("/api/salud")
        assert resp.status_code == 200

    def test_detectar_sin_keys_funciona(
        self, client: TestClient, imagen_cartilla30: bytes, nombre_imagen: str,
    ):
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
        )
        assert resp.status_code == 200


class TestConApiKeys:

    def test_salud_sin_header_es_publico(self, client_con_auth: TestClient):
        resp = client_con_auth.get("/api/salud")
        assert resp.status_code == 200

    def test_detectar_sin_header_retorna_401(
        self, client_con_auth: TestClient, imagen_cartilla30: bytes, nombre_imagen: str,
    ):
        resp = client_con_auth.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
        )
        assert resp.status_code == 401
        assert "invalida" in resp.json()["detail"].lower()

    def test_detectar_con_key_valida(
        self, client_con_auth: TestClient, imagen_cartilla30: bytes, nombre_imagen: str,
    ):
        resp = client_con_auth.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
            headers={"X-API-Key": KEY_VALIDA},
        )
        assert resp.status_code == 200
        assert resp.json()["ok"] is True

    def test_key_inactiva_retorna_401(
        self, client_con_auth: TestClient, imagen_cartilla30: bytes, nombre_imagen: str,
    ):
        resp = client_con_auth.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
            headers={"X-API-Key": KEY_INACTIVA},
        )
        assert resp.status_code == 401

    def test_key_inexistente_retorna_401(
        self, client_con_auth: TestClient, imagen_cartilla30: bytes, nombre_imagen: str,
    ):
        resp = client_con_auth.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
            headers={"X-API-Key": "key-que-no-existe"},
        )
        assert resp.status_code == 401

    def test_response_tiene_request_id(self, client_con_auth: TestClient):
        resp = client_con_auth.get("/api/salud")
        assert "x-request-id" in resp.headers

    def test_plantillas_requiere_auth(self, client_con_auth: TestClient):
        resp = client_con_auth.get("/api/plantillas")
        assert resp.status_code == 401

    def test_plantillas_con_key_valida(self, client_con_auth: TestClient):
        resp = client_con_auth.get(
            "/api/plantillas",
            headers={"X-API-Key": KEY_VALIDA},
        )
        assert resp.status_code == 200


class TestRateLimiting:

    def test_limite_diario_permite_hasta_N(
        self, client_con_auth: TestClient, imagen_cartilla30: bytes, nombre_imagen: str,
    ):
        for i in range(3):
            resp = client_con_auth.post(
                "/api/detectar",
                files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
                data={"modelo": "cartilla30"},
                headers={"X-API-Key": KEY_LIMITADA},
            )
            assert resp.status_code == 200, f"Request {i+1} deberia pasar"

    def test_limite_diario_bloquea_exceso(
        self, client_con_auth: TestClient, imagen_cartilla30: bytes, nombre_imagen: str,
    ):
        for _ in range(3):
            client_con_auth.post(
                "/api/detectar",
                files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
                data={"modelo": "cartilla30"},
                headers={"X-API-Key": KEY_LIMITADA},
            )

        resp = client_con_auth.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
            headers={"X-API-Key": KEY_LIMITADA},
        )
        assert resp.status_code == 429
        assert "limite" in resp.json()["detail"].lower()

    def test_headers_rate_limit_presentes(
        self, client_con_auth: TestClient, imagen_cartilla30: bytes, nombre_imagen: str,
    ):
        resp = client_con_auth.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
            headers={"X-API-Key": KEY_LIMITADA},
        )
        assert "x-ratelimit-limit" in resp.headers
        assert "x-ratelimit-remaining" in resp.headers

    def test_key_sin_limite_no_tiene_headers_rate(
        self, client_con_auth: TestClient, imagen_cartilla30: bytes, nombre_imagen: str,
    ):
        resp = client_con_auth.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
            headers={"X-API-Key": KEY_VALIDA},
        )
        assert "x-ratelimit-limit" not in resp.headers
