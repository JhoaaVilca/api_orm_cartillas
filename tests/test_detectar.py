"""Tests para POST /api/detectar."""

import base64

from fastapi.testclient import TestClient


class TestDetectarExito:

    def test_deteccion_ok(self, client: TestClient, imagen_cartilla30: bytes, nombre_imagen: str):
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["ok"] is True
        assert data["modelo"] == "cartilla30"
        assert "debug_positions" in data
        assert isinstance(data["debug_positions"], dict)
        assert len(data["debug_positions"]) > 0

    def test_detecta_30_preguntas(self, client: TestClient, imagen_cartilla30: bytes, nombre_imagen: str):
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
        )
        data = resp.json()
        assert data["num_preguntas"] == 30
        assert len(data["respuestas"]) == 30

    def test_cada_respuesta_tiene_numero_y_detectada(
        self, client: TestClient, imagen_cartilla30: bytes, nombre_imagen: str
    ):
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
        )
        for r in resp.json()["respuestas"]:
            assert "numero" in r
            assert "detectada" in r
            assert isinstance(r["numero"], int)
            assert 1 <= r["numero"] <= 30

    def test_respuestas_son_letras_validas(
        self, client: TestClient, imagen_cartilla30: bytes, nombre_imagen: str
    ):
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
        )
        letras_validas = {"A", "B", "C", "D", "E", ""}
        for r in resp.json()["respuestas"]:
            assert r["detectada"] in letras_validas, (
                f"Pregunta {r['numero']}: '{r['detectada']}' no es letra valida"
            )

    def test_imagen_verificada_presente(
        self, client: TestClient, imagen_cartilla30: bytes, nombre_imagen: str
    ):
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
        )
        data = resp.json()
        assert data["imagen_verificada"] is not None
        assert len(data["imagen_verificada"]) > 1000

    def test_imagen_verificada_es_base64_valido(
        self, client: TestClient, imagen_cartilla30: bytes, nombre_imagen: str
    ):
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
        )
        b64 = resp.json()["imagen_verificada"]
        decoded = base64.b64decode(b64)
        es_png = decoded[:4] == b"\x89PNG"
        es_jpg = decoded[:2] == b"\xff\xd8"
        assert es_png or es_jpg, "La imagen verificada debe ser PNG o JPEG"

    def test_modelo_por_defecto(self, client: TestClient, imagen_cartilla30: bytes, nombre_imagen: str):
        """Si no se envia modelo, usa cartilla30 por defecto."""
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
        )
        assert resp.status_code == 200
        assert resp.json()["modelo"] == "cartilla30"


class TestDetectarErrores:

    def test_modelo_inexistente(self, client: TestClient, imagen_cartilla30: bytes, nombre_imagen: str):
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "no_existe_xyz"},
        )
        assert resp.status_code == 404
        assert "no_existe_xyz" in resp.json()["detail"]

    def test_imagen_vacia(self, client: TestClient, imagen_vacia: bytes):
        resp = client.post(
            "/api/detectar",
            files={"imagen": ("vacia.png", imagen_vacia, "image/png")},
            data={"modelo": "cartilla30"},
        )
        assert resp.status_code == 400
        assert "vacia" in resp.json()["detail"].lower()

    def test_formato_no_soportado(self, client: TestClient, imagen_txt_falsa: tuple[bytes, str]):
        contenido, nombre = imagen_txt_falsa
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre, contenido, "text/plain")},
            data={"modelo": "cartilla30"},
        )
        assert resp.status_code == 400
        assert "formato" in resp.json()["detail"].lower() or "soportado" in resp.json()["detail"].lower()

    def test_imagen_excede_tamano(self, client: TestClient):
        enorme = b"\x00" * (26 * 1024 * 1024)  # 26 MB (por encima del limite API)
        resp = client.post(
            "/api/detectar",
            files={"imagen": ("enorme.png", enorme, "image/png")},
            data={"modelo": "cartilla30"},
        )
        assert resp.status_code == 413
        assert "limite" in resp.json()["detail"].lower() or "excede" in resp.json()["detail"].lower()
