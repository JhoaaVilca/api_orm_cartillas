"""Tests que verifican que las plantillas en blanco no producen falsos positivos."""

from fastapi.testclient import TestClient


class TestPlantillaEnBlanco30:

    def test_sin_marcas_falsas(
        self, client: TestClient, imagen_cartilla30: bytes, nombre_imagen: str,
    ):
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
        )
        data = resp.json()
        assert data["ok"] is True
        marcadas = [r for r in data["respuestas"] if r["detectada"] not in ("", None)]
        assert len(marcadas) == 0, (
            f"Falsos positivos en cartilla30 en blanco: {len(marcadas)} marcas detectadas. "
            f"Detalles: {[(r['numero'], r['detectada']) for r in marcadas]}"
        )


class TestPlantillaEnBlanco100:

    def test_sin_marcas_falsas(
        self, client: TestClient, imagen_cartilla100: bytes, nombre_imagen_100: str,
    ):
        resp = client.post(
            "/api/detectar",
            files={"imagen": (nombre_imagen_100, imagen_cartilla100, "image/jpeg")},
            data={"modelo": "cartilla100"},
        )
        data = resp.json()
        assert data["ok"] is True
        marcadas = [r for r in data["respuestas"] if r["detectada"] not in ("", None)]
        assert len(marcadas) == 0, (
            f"Falsos positivos en cartilla100 en blanco: {len(marcadas)} marcas detectadas. "
            f"Detalles: {[(r['numero'], r['detectada']) for r in marcadas]}"
        )
