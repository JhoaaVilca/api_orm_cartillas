"""Tests para GET /api/plantillas."""

from fastapi.testclient import TestClient


class TestPlantillas:

    def test_lista_no_vacia(self, client: TestClient):
        resp = client.get("/api/plantillas")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["plantillas"]) >= 3

    def test_cartilla30_presente(self, client: TestClient):
        resp = client.get("/api/plantillas")
        nombres = [p["nombre"] for p in resp.json()["plantillas"]]
        assert "cartilla30" in nombres

    def test_cartilla100_presente(self, client: TestClient):
        resp = client.get("/api/plantillas")
        nombres = [p["nombre"] for p in resp.json()["plantillas"]]
        assert "cartilla100" in nombres

    def test_cartilla30_tiene_30_preguntas(self, client: TestClient):
        resp = client.get("/api/plantillas")
        plantillas = resp.json()["plantillas"]
        cartilla30 = next(p for p in plantillas if p["nombre"] == "cartilla30")
        assert cartilla30["num_preguntas"] == 30

    def test_cartilla100_tiene_100_preguntas(self, client: TestClient):
        resp = client.get("/api/plantillas")
        plantillas = resp.json()["plantillas"]
        cartilla100 = next(p for p in plantillas if p["nombre"] == "cartilla100")
        assert cartilla100["num_preguntas"] == 100

    def test_cartilla30_tiene_config(self, client: TestClient):
        resp = client.get("/api/plantillas")
        plantillas = resp.json()["plantillas"]
        cartilla30 = next(p for p in plantillas if p["nombre"] == "cartilla30")
        assert cartilla30["tiene_config"] is True

    def test_cartilla100_tiene_config(self, client: TestClient):
        resp = client.get("/api/plantillas")
        plantillas = resp.json()["plantillas"]
        cartilla100 = next(p for p in plantillas if p["nombre"] == "cartilla100")
        assert cartilla100["tiene_config"] is True

    def test_academia100_presente(self, client: TestClient):
        resp = client.get("/api/plantillas")
        nombres = [p["nombre"] for p in resp.json()["plantillas"]]
        assert "academia100" in nombres

    def test_academia100_tiene_100_preguntas(self, client: TestClient):
        resp = client.get("/api/plantillas")
        plantillas = resp.json()["plantillas"]
        ac = next(p for p in plantillas if p["nombre"] == "academia100")
        assert ac["num_preguntas"] == 100

    def test_academia100_tiene_config(self, client: TestClient):
        resp = client.get("/api/plantillas")
        plantillas = resp.json()["plantillas"]
        ac = next(p for p in plantillas if p["nombre"] == "academia100")
        assert ac["tiene_config"] is True

    def test_estructura_cada_plantilla(self, client: TestClient):
        resp = client.get("/api/plantillas")
        for p in resp.json()["plantillas"]:
            assert "nombre" in p
            assert "num_preguntas" in p
            assert "tiene_config" in p
            assert isinstance(p["nombre"], str)
            assert isinstance(p["num_preguntas"], int)
            assert isinstance(p["tiene_config"], bool)
