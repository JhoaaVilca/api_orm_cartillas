"""Tests de detección OMR para plantilla academia100v1 con fotos de celular.

Ejecutar:
    .\venv\Scripts\python.exe -m pytest tests\test_academia100v1.py -v
"""
from __future__ import annotations

from pathlib import Path

import pytest

# Importar directamente la función de detección (sin API)
from src.single_image import detect_answers_from_image

RAIZ = Path(__file__).resolve().parent.parent
CARPETA_PRUEBAS = RAIZ / "tests" / "solo-pruebas" / "100v1"
PLANTILLA = RAIZ / "plantillas" / "academia100v1"
SALIDA = RAIZ / "uploads" / "debug" / "100v1_tests" / "_pytest"


def _detectar(nombre_imagen: str) -> dict:
    """Ejecuta detección sobre una imagen de prueba y retorna las respuestas."""
    ruta = CARPETA_PRUEBAS / nombre_imagen
    assert ruta.is_file(), f"No existe imagen de prueba: {ruta}"
    resultado = detect_answers_from_image(
        image_path=ruta,
        output_root=SALIDA,
        template_workspace=PLANTILLA,
    )
    return resultado


# ── Fixtures ──────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def resultado_test2():
    return _detectar("test2.jpeg")


@pytest.fixture(scope="module")
def resultado_test3():
    return _detectar("test3.jpeg")


@pytest.fixture(scope="module")
def resultado_test5():
    return _detectar("test5.jpeg")


@pytest.fixture(scope="module")
def resultado_test7():
    return _detectar("test7.jpeg")


@pytest.fixture(scope="module")
def resultado_test9():
    return _detectar("test9.jpeg")


# ── Helpers ───────────────────────────────────────────────────────

def _extraer_respuestas(resultado: dict) -> dict:
    """Extrae dict {qN: letra} de las answers."""
    answers = resultado["answers"]
    return {k: v for k, v in answers.items() if k.startswith("q")}


def _extraer_dni(resultado: dict) -> str:
    """Reconstruye DNI desde dígitos individuales."""
    answers = resultado["answers"]
    digits = sorted(
        ((k, v) for k, v in answers.items() if k.startswith("d")),
        key=lambda t: int(t[0][1:]),
    )
    return "".join(v for _, v in digits if v and v.strip())


# ── Tests: Detección básica debe funcionar ────────────────────────

class TestDeteccionBasica:
    """Todas las imágenes de prueba deben procesarse sin errores."""

    @pytest.mark.parametrize("imagen", [
        "test2.jpeg", "test3.jpeg", "test4.jpeg", "test5.jpeg",
        "test6.jpeg", "test7.jpeg", "test8.jpeg", "test9.jpeg",
    ])
    def test_deteccion_ok(self, imagen):
        resultado = _detectar(imagen)
        assert resultado["ok"] is True, f"Error en {imagen}: {resultado.get('error')}"

    @pytest.mark.parametrize("imagen", [
        "test2.jpeg", "test3.jpeg", "test5.jpeg", "test7.jpeg", "test9.jpeg",
    ])
    def test_100_preguntas_detectadas(self, imagen):
        resultado = _detectar(imagen)
        respuestas = _extraer_respuestas(resultado)
        assert len(respuestas) == 100, f"{imagen}: esperaba 100 preguntas, obtuvo {len(respuestas)}"


# ── Tests: DNI ────────────────────────────────────────────────────

class TestDNI:
    """El DNI debe detectarse correctamente para las imágenes con buena exposición."""

    def test_dni_test2(self, resultado_test2):
        assert _extraer_dni(resultado_test2) == "74329631"

    def test_dni_test3(self, resultado_test3):
        assert _extraer_dni(resultado_test3) == "74329631"

    def test_dni_test5(self, resultado_test5):
        assert _extraer_dni(resultado_test5) == "74113061"

    def test_dni_test7(self, resultado_test7):
        assert _extraer_dni(resultado_test7) == "74113061"

    def test_dni_test9(self, resultado_test9):
        assert _extraer_dni(resultado_test9) == "74329631"


# ── Tests: Respuestas específicas verificadas manualmente ─────────

class TestRespuestasVerificadas:
    """Respuestas verificadas visualmente contra las imágenes originales."""

    def test_primeras_preguntas_test2(self, resultado_test2):
        """test2.jpeg: alumna Reyes Angulo, DNI 74329631"""
        r = _extraer_respuestas(resultado_test2)
        # Verificadas visualmente en la imagen
        assert r["q1"] == "B"
        assert r["q2"] == "A"
        assert r["q3"] == "B"
        assert r["q4"] == "D"
        assert r["q6"] == "B"
        assert r["q8"] == "B"
        assert r["q9"] == "B"

    def test_primeras_preguntas_test5(self, resultado_test5):
        """test5.jpeg: alumna Castillo López, DNI 74113061"""
        r = _extraer_respuestas(resultado_test5)
        assert r["q1"] == "A"
        assert r["q2"] == "D"
        assert r["q3"] == "B"
        assert r["q4"] == "C"
        assert r["q6"] == "C"
        assert r["q7"] == "C"
        assert r["q8"] == "A"


# ── Tests: Sin multi-marcados ────────────────────────────────────

class TestSinMultiMarcados:
    """Las fotos de celular no deben producir multi-marcados falsos."""

    @pytest.mark.parametrize("imagen", [
        "test2.jpeg", "test3.jpeg", "test4.jpeg", "test5.jpeg",
        "test6.jpeg", "test7.jpeg", "test8.jpeg", "test9.jpeg",
    ])
    def test_sin_multi_marcados(self, imagen):
        resultado = _detectar(imagen)
        respuestas = _extraer_respuestas(resultado)
        multi = [k for k, v in respuestas.items() if v and len(v.strip()) > 1]
        assert len(multi) == 0, (
            f"{imagen}: {len(multi)} preguntas multi-marcadas: "
            f"{[(k, respuestas[k]) for k in multi[:5]]}"
        )


# ── Tests: Consistencia entre fotos de la misma cartilla ─────────

class TestConsistenciaFotos:
    """Fotos del mismo alumno desde distintos ángulos deben dar las mismas respuestas básicas."""

    def test_consistencia_dni_reyes(self, resultado_test2, resultado_test3, resultado_test9):
        """test2, test3, test9 son de la misma alumna (Reyes Angulo)."""
        dni2 = _extraer_dni(resultado_test2)
        dni3 = _extraer_dni(resultado_test3)
        dni9 = _extraer_dni(resultado_test9)
        assert dni2 == dni3 == dni9 == "74329631"

    def test_consistencia_dni_castillo(self, resultado_test5, resultado_test7):
        """test5, test7 son de la misma alumna (Castillo López)."""
        dni5 = _extraer_dni(resultado_test5)
        dni7 = _extraer_dni(resultado_test7)
        assert dni5 == dni7 == "74113061"

    def test_primeras_preguntas_coinciden_reyes(self, resultado_test2, resultado_test3):
        """Las primeras preguntas bien marcadas deben coincidir entre fotos."""
        r2 = _extraer_respuestas(resultado_test2)
        r3 = _extraer_respuestas(resultado_test3)
        # Solo verificamos las que tienen respuesta clara en ambas
        for q in ["q1", "q2", "q3", "q4"]:
            val2, val3 = r2.get(q, "").strip(), r3.get(q, "").strip()
            if val2 and val3:  # ambas tienen valor
                assert val2 == val3, f"{q}: test2={val2} vs test3={val3}"
