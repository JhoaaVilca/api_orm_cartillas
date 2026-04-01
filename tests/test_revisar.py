"""Tests para POST /api/revisar."""

import json

from fastapi.testclient import TestClient


class TestRevisarExito:

    def test_revision_ok(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
        clave_ejemplo_30: dict,
        limpiar_debug,
    ):
        resp = client.post(
            "/api/revisar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30", "clave": json.dumps(clave_ejemplo_30)},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["ok"] is True
        assert data["modelo"] == "cartilla30"
        assert "debug_positions" in data
        assert isinstance(data["debug_positions"], dict)
        assert len(data["debug_positions"]) > 0

    def test_tiene_imagen_revision_url(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
        clave_ejemplo_30: dict,
        limpiar_debug,
    ):
        resp = client.post(
            "/api/revisar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30", "clave": json.dumps(clave_ejemplo_30)},
        )
        data = resp.json()
        assert data["imagen_revision_url"] is not None
        assert data["imagen_revision_url"].startswith("/uploads/debug/")

    def test_ruta_debug_presente(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
        clave_ejemplo_30: dict,
        limpiar_debug,
    ):
        resp = client.post(
            "/api/revisar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30", "clave": json.dumps(clave_ejemplo_30)},
        )
        data = resp.json()
        assert data["ruta_debug"] is not None
        assert data["ruta_debug"].startswith("debug/")
        assert data["ruta_debug"].endswith(".png")

    def test_tiene_resumen_con_invalidas(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
        clave_ejemplo_30: dict,
        limpiar_debug,
    ):
        resp = client.post(
            "/api/revisar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30", "clave": json.dumps(clave_ejemplo_30)},
        )
        resumen = resp.json()["resumen"]
        assert "invalidas" in resumen
        total = resumen["correctas"] + resumen["incorrectas"] + resumen["invalidas"] + resumen["sin_respuesta"]
        assert total == 30

    def test_respuestas_calificadas(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
        clave_ejemplo_30: dict,
        limpiar_debug,
    ):
        resp = client.post(
            "/api/revisar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30", "clave": json.dumps(clave_ejemplo_30)},
        )
        data = resp.json()
        assert data["num_preguntas"] == 30
        marcas_validas = {"C", "X", "I", None}
        for r in data["respuestas"]:
            assert r["marca"] in marcas_validas


class TestRevisarAcademia100:
    """Regresion: /api/revisar con plantilla academia (q + d0..8) no debe devolver 500."""

    def test_revision_academia100_ok(
        self,
        client: TestClient,
        imagen_pequena_omr: bytes,
        clave_ejemplo_100: dict,
        limpiar_debug,
    ):
        resp = client.post(
            "/api/revisar",
            files={"imagen": ("prueba.png", imagen_pequena_omr, "image/png")},
            data={"modelo": "academia100", "clave": json.dumps(clave_ejemplo_100)},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["ok"] is True
        assert data["num_preguntas"] == 100
        assert "dni" in data
        assert isinstance(data["dni"], str)
        assert len(data["dni"]) in (0, 9)
        assert data["imagen_revision_url"] is not None
        assert data["ruta_debug"] is not None

    def test_extraer_dni_normaliza_multimarca(self):
        from zipdetector.api.app import _extraer_dni

        resultado = {
            "answers": {
                "d0": "03",
                "d1": "1",
                "d2": "4",
                "d3": "9",
                "d4": "2",
                "d5": "7",
                "d6": "1",
                "d7": "6",
                "d8": "0",
            },
            "output_columns_order": [f"d{i}" for i in range(9)],
        }

        dni = _extraer_dni(resultado)
        assert dni.isdigit()
        assert len(dni) == 9


class TestRevisarErrores:

    def test_clave_invalida(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
    ):
        resp = client.post(
            "/api/revisar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30", "clave": "no-json"},
        )
        assert resp.status_code == 400

    def test_modelo_inexistente(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
    ):
        resp = client.post(
            "/api/revisar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "fantasma", "clave": '{"1":"A"}'},
        )
        assert resp.status_code == 404

    def test_imagen_vacia(self, client: TestClient, imagen_vacia: bytes):
        resp = client.post(
            "/api/revisar",
            files={"imagen": ("vacia.png", imagen_vacia, "image/png")},
            data={"modelo": "cartilla30", "clave": '{"1":"A"}'},
        )
        assert resp.status_code == 400
