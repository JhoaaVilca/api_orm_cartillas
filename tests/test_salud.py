"""Tests para GET /api/salud."""

from fastapi.testclient import TestClient


class TestSalud:

    def test_status_ok(self, client: TestClient):
        resp = client.get("/api/salud")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["motor"] == "cargado"

    def test_plantillas_disponibles_es_entero(self, client: TestClient):
        resp = client.get("/api/salud")
        data = resp.json()
        assert isinstance(data["plantillas_disponibles"], int)
        assert data["plantillas_disponibles"] >= 1

    def test_campos_presentes(self, client: TestClient):
        resp = client.get("/api/salud")
        data = resp.json()
        assert "status" in data
        assert "motor" in data
        assert "plantillas_disponibles" in data
