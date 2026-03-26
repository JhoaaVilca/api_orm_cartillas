"""Tests para POST /api/detectar con cartilla100."""

from fastapi.testclient import TestClient


class TestDetectar100Exito:

    def test_deteccion_ok(self, client: TestClient, imagen_cartilla100: bytes, nombre_imagen_100: str):
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen_100, imagen_cartilla100, "image/jpeg")},
            data={"modelo": "cartilla100"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["ok"] is True
        assert data["modelo"] == "cartilla100"

    def test_detecta_100_preguntas(self, client: TestClient, imagen_cartilla100: bytes, nombre_imagen_100: str):
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen_100, imagen_cartilla100, "image/jpeg")},
            data={"modelo": "cartilla100"},
        )
        data = resp.json()
        assert data["num_preguntas"] == 100
        assert len(data["respuestas"]) == 100

    def test_cada_respuesta_tiene_numero_y_detectada(
        self, client: TestClient, imagen_cartilla100: bytes, nombre_imagen_100: str,
    ):
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen_100, imagen_cartilla100, "image/jpeg")},
            data={"modelo": "cartilla100"},
        )
        for r in resp.json()["respuestas"]:
            assert "numero" in r
            assert "detectada" in r
            assert isinstance(r["numero"], int)
            assert 1 <= r["numero"] <= 100

    def test_plantilla_en_blanco_no_detecta_marcas(
        self, client: TestClient, imagen_cartilla100: bytes, nombre_imagen_100: str,
    ):
        """Una plantilla en blanco no deberia detectar ninguna respuesta marcada."""
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen_100, imagen_cartilla100, "image/jpeg")},
            data={"modelo": "cartilla100"},
        )
        data = resp.json()
        marcadas = [r for r in data["respuestas"] if r["detectada"] not in ("", None)]
        assert len(marcadas) == 0, (
            f"Se esperaban 0 marcas en plantilla en blanco, se encontraron {len(marcadas)}: "
            f"{[(r['numero'], r['detectada']) for r in marcadas]}"
        )

    def test_respuestas_son_letras_validas(
        self, client: TestClient, imagen_cartilla100: bytes, nombre_imagen_100: str,
    ):
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen_100, imagen_cartilla100, "image/jpeg")},
            data={"modelo": "cartilla100"},
        )
        letras_validas = {"A", "B", "C", "D", "E", ""}
        for r in resp.json()["respuestas"]:
            assert r["detectada"] in letras_validas, (
                f"Pregunta {r['numero']}: '{r['detectada']}' no es letra valida"
            )
