"""Tests de robustez: validación de calidad, corrección de iluminación,
y validación de alineación.

Ejecutar:
    .\\venv\\Scripts\\python.exe -m pytest tests\\test_robustez.py -v
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from src.single_image import detect_answers_from_image
from src.validators.quality import evaluar_calidad, evaluar_nitidez, CalidadImagen
from src.processors.IlluminationCorrection import corregir_iluminacion

RAIZ = Path(__file__).resolve().parent.parent
CARPETA_PRUEBAS = RAIZ / "tests" / "solo-pruebas" / "100v1"
PLANTILLA = RAIZ / "plantillas" / "academia100v1"
SALIDA = RAIZ / "uploads" / "debug" / "robustez_tests"


def _cargar_test_image(nombre: str = "test2.jpeg") -> np.ndarray:
    ruta = CARPETA_PRUEBAS / nombre
    img = cv2.imread(str(ruta), cv2.IMREAD_GRAYSCALE)
    assert img is not None, f"No se pudo cargar {ruta}"
    return img


def _detectar(nombre_imagen: str) -> dict:
    ruta = CARPETA_PRUEBAS / nombre_imagen
    assert ruta.is_file(), f"No existe imagen: {ruta}"
    return detect_answers_from_image(
        image_path=ruta,
        output_root=SALIDA,
        template_workspace=PLANTILLA,
    )


# ── Tests: Validador de calidad ──────────────────────────────────

class TestValidadorCalidad:
    """Tests unitarios para src/validators/quality.py"""

    def test_imagen_normal_es_aceptable(self):
        img = _cargar_test_image()
        calidad = evaluar_calidad(img)
        assert calidad.es_aceptable is True
        assert calidad.error_bloqueante is None
        assert calidad.nitidez > 0
        assert calidad.brillo_medio > 0

    def test_imagen_borrosa_detectada(self):
        img = _cargar_test_image()
        # Blur extremo
        blurred = cv2.GaussianBlur(img, (51, 51), 30)
        calidad = evaluar_calidad(blurred)
        assert calidad.nitidez < 50
        assert len(calidad.advertencias) > 0
        assert any("borrosa" in a.lower() or "nitidez" in a.lower() for a in calidad.advertencias)

    def test_imagen_muy_borrosa_rechazada(self):
        img = _cargar_test_image()
        # Blur extremisimo
        blurred = cv2.GaussianBlur(img, (101, 101), 50)
        calidad = evaluar_calidad(blurred)
        assert calidad.es_aceptable is False
        assert calidad.error_bloqueante is not None

    def test_imagen_oscura_advertencia(self):
        img = _cargar_test_image()
        dark = (img * 0.15).astype(np.uint8)
        calidad = evaluar_calidad(dark)
        assert any("oscura" in a.lower() for a in calidad.advertencias)

    def test_imagen_muy_oscura_rechazada(self):
        img = np.zeros((800, 1200), dtype=np.uint8) + 5  # casi negro
        calidad = evaluar_calidad(img)
        assert calidad.es_aceptable is False

    def test_imagen_sobreexpuesta_advertencia(self):
        # Imagen brillante con textura (ruido) para evitar rechazo por nitidez
        rng = np.random.default_rng(42)
        img = np.clip(rng.integers(220, 255, size=(800, 1200)), 0, 255).astype(np.uint8)
        calidad = evaluar_calidad(img)
        assert any("sobreexpuesta" in a.lower() or "brillo" in a.lower() for a in calidad.advertencias)

    def test_imagen_muy_pequena_rechazada(self):
        img = np.zeros((200, 300), dtype=np.uint8) + 128
        calidad = evaluar_calidad(img)
        assert calidad.es_aceptable is False
        assert "Resolución insuficiente" in (calidad.error_bloqueante or "")

    def test_resolucion_baja_advertencia(self):
        img = np.zeros((500, 700), dtype=np.uint8) + 128
        calidad = evaluar_calidad(img)
        assert any("Resolución baja" in a for a in calidad.advertencias)

    def test_to_dict(self):
        img = _cargar_test_image()
        calidad = evaluar_calidad(img)
        d = calidad.to_dict()
        assert "nitidez" in d
        assert "brillo_medio" in d
        assert "contraste" in d
        assert "es_aceptable" in d


# ── Tests: Corrección de iluminación ──────────────────────────────

class TestCorreccionIluminacion:
    """Tests para IlluminationCorrection."""

    def test_correccion_no_rompe_imagen(self):
        img = _cargar_test_image()
        corrected = corregir_iluminacion(img)
        assert corrected is not None
        assert corrected.shape == img.shape
        assert corrected.dtype == np.uint8

    def test_elimina_sombra_simulada(self):
        img = _cargar_test_image()
        # Simular sombra en la mitad izquierda
        h, w = img.shape
        shadow = img.copy()
        shadow[:, :w // 2] = np.clip(shadow[:, :w // 2].astype(int) - 80, 0, 255).astype(np.uint8)

        corrected = corregir_iluminacion(shadow)

        # El contraste entre las dos mitades debe ser menor que en la imagen con sombra
        left_orig = np.mean(shadow[:, :w // 2])
        right_orig = np.mean(shadow[:, w // 2:])
        diff_orig = abs(right_orig - left_orig)

        left_corr = np.mean(corrected[:, :w // 2])
        right_corr = np.mean(corrected[:, w // 2:])
        diff_corr = abs(right_corr - left_corr)

        assert diff_corr < diff_orig, (
            f"La corrección no redujo la diferencia de sombra: "
            f"original={diff_orig:.1f} vs corregida={diff_corr:.1f}"
        )

    def test_correccion_mantiene_rango(self):
        img = _cargar_test_image()
        corrected = corregir_iluminacion(img)
        assert corrected.min() >= 0
        assert corrected.max() <= 255


# ── Tests: Calidad en pipeline de detección ───────────────────────

class TestCalidadEnPipeline:
    """Tests que verifican que calidad_imagen se incluye en el resultado."""

    def test_deteccion_incluye_calidad(self):
        resultado = _detectar("test2.jpeg")
        assert resultado["ok"] is True
        assert "calidad_imagen" in resultado
        ci = resultado["calidad_imagen"]
        assert ci is not None
        assert ci["es_aceptable"] is True
        assert ci["nitidez"] > 0

    def test_deteccion_incluye_calidad_alineacion(self):
        resultado = _detectar("test2.jpeg")
        assert resultado["ok"] is True
        assert "calidad_alineacion" in resultado
        ca = resultado["calidad_alineacion"]
        assert ca is not None
        assert "matches" in ca
        assert "calidad" in ca
        assert ca["calidad"] in ("BUENA", "REGULAR", "BAJA")

    def test_todas_imagenes_tienen_calidad(self):
        for img_name in ["test2.jpeg", "test5.jpeg", "test9.jpeg"]:
            resultado = _detectar(img_name)
            assert resultado["ok"] is True, f"Fallo en {img_name}"
            assert resultado["calidad_imagen"] is not None, f"Sin calidad en {img_name}"
            assert resultado["calidad_alineacion"] is not None, f"Sin alineación en {img_name}"


# ── Tests: Detección con imágenes degradadas ──────────────────────

class TestDeteccionDegradada:
    """Tests con imágenes sintéticamente degradadas."""

    @pytest.fixture(scope="class")
    def resultado_normal(self):
        return _detectar("test2.jpeg")

    def _guardar_y_detectar(self, img: np.ndarray, nombre: str) -> dict:
        """Guarda imagen temporal y ejecuta detección."""
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False, dir=str(SALIDA)) as f:
            cv2.imwrite(f.name, img)
            return detect_answers_from_image(
                image_path=f.name,
                output_root=SALIDA,
                template_workspace=PLANTILLA,
            )

    def test_deteccion_con_blur_leve(self, resultado_normal):
        """Blur leve no debe romper la detección."""
        img = _cargar_test_image()
        blurred = cv2.GaussianBlur(img, (5, 5), 1.5)
        resultado = self._guardar_y_detectar(blurred, "blur_leve")
        assert resultado["ok"] is True
        # Debe detectar al menos 90 de 100 preguntas respondidas
        answers = resultado.get("answers", {})
        preguntas = {k: v for k, v in answers.items() if k.startswith("q")}
        assert len(preguntas) == 100

    def test_deteccion_con_brillo_bajo(self, resultado_normal):
        """Imagen oscurecida debe seguir funcionando."""
        img = _cargar_test_image()
        dark = np.clip(img.astype(int) - 60, 0, 255).astype(np.uint8)
        resultado = self._guardar_y_detectar(dark, "brillo_bajo")
        assert resultado["ok"] is True

    def test_deteccion_con_brillo_alto(self, resultado_normal):
        """Imagen aclarada debe seguir funcionando."""
        img = _cargar_test_image()
        bright = np.clip(img.astype(int) + 50, 0, 255).astype(np.uint8)
        resultado = self._guardar_y_detectar(bright, "brillo_alto")
        assert resultado["ok"] is True

    def test_deteccion_con_bajo_contraste(self, resultado_normal):
        """Bajo contraste debe seguir detectando."""
        img = _cargar_test_image()
        # Comprimir rango dinámico al 50%
        low_contrast = np.clip(
            64 + (img.astype(float) * 0.5), 0, 255
        ).astype(np.uint8)
        resultado = self._guardar_y_detectar(low_contrast, "bajo_contraste")
        assert resultado["ok"] is True

    def test_deteccion_con_sombra_parcial(self, resultado_normal):
        """Sombra en una mitad no debe destruir la detección."""
        img = _cargar_test_image()
        h, w = img.shape
        shadow = img.copy()
        shadow[:, :w // 2] = np.clip(shadow[:, :w // 2].astype(int) - 50, 0, 255).astype(np.uint8)
        resultado = self._guardar_y_detectar(shadow, "sombra_parcial")
        assert resultado["ok"] is True
