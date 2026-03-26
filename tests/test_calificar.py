"""Tests para POST /api/calificar."""

import json

from fastapi.testclient import TestClient


class TestCalificarExito:

    def test_calificacion_ok(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
        clave_ejemplo_30: dict,
    ):
        resp = client.post(
            "/api/calificar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30", "clave": json.dumps(clave_ejemplo_30)},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["ok"] is True
        assert data["modelo"] == "cartilla30"

    def test_tiene_30_respuestas(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
        clave_ejemplo_30: dict,
    ):
        resp = client.post(
            "/api/calificar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30", "clave": json.dumps(clave_ejemplo_30)},
        )
        data = resp.json()
        assert data["num_preguntas"] == 30
        assert len(data["respuestas"]) == 30

    def test_respuestas_tienen_campos_calificacion(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
        clave_ejemplo_30: dict,
    ):
        resp = client.post(
            "/api/calificar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30", "clave": json.dumps(clave_ejemplo_30)},
        )
        for r in resp.json()["respuestas"]:
            assert "numero" in r
            assert "detectada" in r
            assert "correcta" in r
            assert "puntos" in r
            assert "marca" in r

    def test_resumen_presente_y_coherente(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
        clave_ejemplo_30: dict,
    ):
        resp = client.post(
            "/api/calificar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30", "clave": json.dumps(clave_ejemplo_30)},
        )
        resumen = resp.json()["resumen"]
        assert "correctas" in resumen
        assert "incorrectas" in resumen
        assert "invalidas" in resumen
        assert "sin_respuesta" in resumen
        assert "puntaje" in resumen
        assert "puntaje_posible" in resumen
        assert "porcentaje" in resumen
        total = resumen["correctas"] + resumen["incorrectas"] + resumen["invalidas"] + resumen["sin_respuesta"]
        assert total == 30, f"Suma de correctas+incorrectas+invalidas+sin_respuesta debe ser 30, fue {total}"

    def test_marca_C_o_X_o_null(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
        clave_ejemplo_30: dict,
    ):
        resp = client.post(
            "/api/calificar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30", "clave": json.dumps(clave_ejemplo_30)},
        )
        marcas_validas = {"C", "X", "I", None}
        for r in resp.json()["respuestas"]:
            assert r["marca"] in marcas_validas, (
                f"Pregunta {r['numero']}: marca '{r['marca']}' invalida"
            )

    def test_puntos_custom(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
        clave_ejemplo_30: dict,
    ):
        """Verifica que puntos_correcto y puntos_incorrecto customizados se apliquen."""
        resp = client.post(
            "/api/calificar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={
                "modelo": "cartilla30",
                "clave": json.dumps(clave_ejemplo_30),
                "puntos_correcto": "2.0",
                "puntos_incorrecto": "-0.5",
                "puntaje_posible": "60.0",
            },
        )
        data = resp.json()
        assert data["ok"] is True
        assert data["resumen"]["puntaje_posible"] == 60.0
        for r in data["respuestas"]:
            if r["marca"] == "C":
                assert r["puntos"] == 2.0
            elif r["marca"] == "X":
                assert r["puntos"] == -0.5

    def test_imagen_verificada_presente(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
        clave_ejemplo_30: dict,
    ):
        resp = client.post(
            "/api/calificar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30", "clave": json.dumps(clave_ejemplo_30)},
        )
        data = resp.json()
        assert data["imagen_verificada"] is not None
        assert len(data["imagen_verificada"]) > 1000

    def test_clave_parcial(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
    ):
        """Clave con menos preguntas que las detectadas: las sin clave no se califican."""
        clave_parcial = {str(i): "B" for i in range(1, 11)}  # solo 10 preguntas
        resp = client.post(
            "/api/calificar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30", "clave": json.dumps(clave_parcial)},
        )
        data = resp.json()
        assert data["ok"] is True
        assert data["num_preguntas"] == 30


class TestCalificarErrores:

    def test_clave_json_invalido(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
    ):
        resp = client.post(
            "/api/calificar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30", "clave": "esto no es json"},
        )
        assert resp.status_code == 400
        assert "json" in resp.json()["detail"].lower()

    def test_clave_json_array_en_vez_de_dict(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
    ):
        """Un array JSON valido pero no es el formato esperado (dict)."""
        resp = client.post(
            "/api/calificar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30", "clave": '["A","B","C"]'},
        )
        assert resp.status_code == 400
        assert "json" in resp.json()["detail"].lower()

    def test_modelo_inexistente(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
    ):
        resp = client.post(
            "/api/calificar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "fantasma", "clave": '{"1":"A"}'},
        )
        assert resp.status_code == 404

    def test_imagen_vacia(self, client: TestClient, imagen_vacia: bytes):
        resp = client.post(
            "/api/calificar",
            files={"imagen": ("vacia.png", imagen_vacia, "image/png")},
            data={"modelo": "cartilla30", "clave": '{"1":"A"}'},
        )
        assert resp.status_code == 400

    def test_sin_campo_clave(
        self,
        client: TestClient,
        imagen_cartilla30: bytes,
        nombre_imagen: str,
    ):
        """El campo 'clave' es obligatorio en /api/calificar."""
        resp = client.post(
            "/api/calificar",
            files={"imagen": (nombre_imagen, imagen_cartilla30, "image/png")},
            data={"modelo": "cartilla30"},
        )
        assert resp.status_code == 422
