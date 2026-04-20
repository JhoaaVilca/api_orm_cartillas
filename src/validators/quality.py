"""Validadores de calidad de imagen para fotos de celular."""

from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass
class CalidadImagen:
    """Resultado de la validación de calidad de la imagen."""
    nitidez: float = 0.0
    brillo_medio: float = 0.0
    contraste: float = 0.0
    resolucion_min: int = 0
    ancho: int = 0
    alto: int = 0
    es_aceptable: bool = True
    advertencias: list[str] = field(default_factory=list)
    error_bloqueante: str | None = None

    def to_dict(self) -> dict:
        return {
            "nitidez": round(self.nitidez, 1),
            "brillo_medio": round(self.brillo_medio, 1),
            "contraste": round(self.contraste, 1),
            "resolucion_min": self.resolucion_min,
            "ancho": self.ancho,
            "alto": self.alto,
            "es_aceptable": self.es_aceptable,
            "advertencias": self.advertencias,
            "error_bloqueante": self.error_bloqueante,
        }


# ── Umbrales configurables ────────────────────────────────────────

UMBRAL_NITIDEZ = 50.0          # Varianza del Laplaciano
UMBRAL_BRILLO_MIN = 40.0       # Media de píxeles (muy oscura)
UMBRAL_BRILLO_MAX = 230.0      # Media de píxeles (sobreexpuesta)
UMBRAL_CONTRASTE_MIN = 30.0    # Desviación estándar de intensidades
UMBRAL_RESOLUCION_MIN = 600    # Dimensión menor mínima en píxeles


def evaluar_nitidez(gray: np.ndarray) -> float:
    """Calcula la varianza del Laplaciano como medida de nitidez."""
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def evaluar_brillo(gray: np.ndarray) -> float:
    """Calcula el brillo medio de la imagen."""
    return float(np.mean(gray))


def evaluar_contraste(gray: np.ndarray) -> float:
    """Calcula el contraste como desviación estándar de la imagen."""
    return float(np.std(gray))


def evaluar_calidad(gray: np.ndarray) -> CalidadImagen:
    """Evalúa la calidad de una imagen en escala de grises.

    Retorna un CalidadImagen con advertencias y/o error bloqueante.
    Las advertencias no impiden el procesamiento; los errores bloqueantes sí.
    """
    h, w = gray.shape[:2]
    calidad = CalidadImagen(
        ancho=w,
        alto=h,
        resolucion_min=min(h, w),
    )

    calidad.nitidez = evaluar_nitidez(gray)
    calidad.brillo_medio = evaluar_brillo(gray)
    calidad.contraste = evaluar_contraste(gray)

    # ── Resolución ──
    if calidad.resolucion_min < UMBRAL_RESOLUCION_MIN:
        calidad.advertencias.append(
            f"Resolución baja ({w}x{h}). Mínimo recomendado: {UMBRAL_RESOLUCION_MIN}px en el lado menor."
        )
        if calidad.resolucion_min < 150:
            calidad.es_aceptable = False
            calidad.error_bloqueante = (
                f"Resolución insuficiente ({w}x{h}). "
                "La imagen es demasiado pequeña para detectar burbujas."
            )
            return calidad

    # ── Nitidez (blur) ──
    if calidad.nitidez < UMBRAL_NITIDEZ:
        calidad.advertencias.append(
            f"Imagen borrosa (nitidez={calidad.nitidez:.0f}, mínimo={UMBRAL_NITIDEZ:.0f}). "
            "Mantenga el celular estable y enfoque bien."
        )
        if calidad.nitidez < 15.0:
            calidad.es_aceptable = False
            calidad.error_bloqueante = (
                "La imagen está muy borrosa. "
                "Acerque el celular a la cartilla y manténgalo estable al tomar la foto."
            )
            return calidad

    # ── Brillo ──
    if calidad.brillo_medio < UMBRAL_BRILLO_MIN:
        calidad.advertencias.append(
            f"Imagen muy oscura (brillo={calidad.brillo_medio:.0f}). "
            "Busque mejor iluminación."
        )
        if calidad.brillo_medio < 20.0:
            calidad.es_aceptable = False
            calidad.error_bloqueante = (
                "La imagen está extremadamente oscura. Tome la foto con mejor iluminación."
            )
            return calidad

    if calidad.brillo_medio > UMBRAL_BRILLO_MAX:
        calidad.advertencias.append(
            f"Imagen sobreexpuesta (brillo={calidad.brillo_medio:.0f}). "
            "Evite flash directo o luz excesiva."
        )

    # ── Contraste ──
    if calidad.contraste < UMBRAL_CONTRASTE_MIN:
        calidad.advertencias.append(
            f"Bajo contraste (contraste={calidad.contraste:.0f}). "
            "Las marcas de lápiz serán difíciles de detectar."
        )

    return calidad
