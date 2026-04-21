"""
Corrección de iluminación para fotos de celular.

Elimina sombras parciales y normaliza el brillo de la imagen
usando la técnica de sustracción de fondo por dilatación + medianBlur,
más ajuste automático de brillo/contraste y CLAHE.
"""
import cv2
import numpy as np

from src.processors.interfaces.ImagePreprocessor import ImagePreprocessor
from src.logger import logger


class IlluminationCorrection(ImagePreprocessor):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        options = self.options or {}
        self.kernel_size = int(options.get("kernelSize", 7))
        self.blur_size = int(options.get("blurSize", 21))
        self.use_clahe = options.get("useClahe", True)
        self.clahe_clip_limit = float(options.get("claheClipLimit", 2.0))
        self.clahe_grid_size = tuple(options.get("claheGridSize", (8, 8)))
        self.auto_brightness = options.get("autoBrightness", True)
        self.brightness_alpha = float(options.get("brightnessAlpha", 1.1))
        self.contrast_alpha = float(options.get("contrastAlpha", 1.15))

    def __str__(self):
        return (
            f"IlluminationCorrection(k={self.kernel_size}, b={self.blur_size}, "
            f"clahe={self.use_clahe}, bright={self.auto_brightness})"
        )

    def apply_filter(self, image, _file_path):
        if image is None:
            return image

        logger.debug("IlluminationCorrection: aplicando corrección de sombras")
        corrected = corregir_iluminacion(
            image,
            kernel_size=self.kernel_size,
            blur_size=self.blur_size,
            use_clahe=self.use_clahe,
            clahe_clip_limit=self.clahe_clip_limit,
            clahe_grid_size=self.clahe_grid_size,
            auto_brightness=self.auto_brightness,
            brightness_alpha=self.brightness_alpha,
            contrast_alpha=self.contrast_alpha,
        )
        return corrected


def corregir_iluminacion(
    gray: np.ndarray,
    kernel_size: int = 7,
    blur_size: int = 21,
    use_clahe: bool = True,
    clahe_clip_limit: float = 2.0,
    clahe_grid_size: tuple = (8, 8),
    auto_brightness: bool = True,
    brightness_alpha: float = 1.1,
    contrast_alpha: float = 1.15,
) -> np.ndarray:
    """Elimina sombras y normaliza iluminación.

    Pasos:
    1. Dilatar la imagen para obtener el fondo (sin marcas de lápiz)
    2. MedianBlur para suavizar el fondo estimado
    3. Restar fondo de la imagen original → solo quedan las marcas
    4. Normalizar al rango completo [0, 255]
    5. Aplicar CLAHE para mejorar contraste local (opcional)
    6. Ajuste automático de brillo y contraste (opcional)
    """
    # 1. Dilatar: las marcas oscuras desaparecen, queda solo el fondo
    kernel = np.ones((kernel_size, kernel_size), np.uint8)
    dilated = cv2.dilate(gray, kernel)

    # 2. Suavizar: elimina artefactos de la dilatación
    bg = cv2.medianBlur(dilated, blur_size)

    # 3. Diferencia: fondo uniforme - original = solo marcas oscuras
    #    Invertimos para que marcas sean oscuras (255 - abs(original - fondo))
    diff = 255 - cv2.absdiff(gray, bg)

    # 4. Normalizar al rango completo
    result = cv2.normalize(diff, None, alpha=0, beta=255, norm_type=cv2.NORM_MINMAX)

    # 5. CLAHE: mejora contraste local adaptativo
    if use_clahe:
        clahe = cv2.createCLAHE(clipLimit=clahe_clip_limit, tileGridSize=clahe_grid_size)
        result = clahe.apply(result)

    # 6. Ajuste automático de brillo y contraste
    if auto_brightness:
        result = ajustar_brillo_contraste(result, brightness_alpha, contrast_alpha)

    return result


def ajustar_brillo_contraste(
    image: np.ndarray,
    brightness_alpha: float = 1.1,
    contrast_alpha: float = 1.15,
) -> np.ndarray:
    """Ajusta el brillo y contraste de la imagen.

    Args:
        image: Imagen en escala de grises
        brightness_alpha: Factor de brillo (1.0 = sin cambio, >1.0 = más brillante)
        contrast_alpha: Factor de contraste (1.0 = sin cambio, >1.0 = más contraste)

    Returns:
        Imagen con brillo y contraste ajustados
    """
    # Ajuste de brillo: agregar valor constante
    brightness_offset = int((brightness_alpha - 1.0) * 128)
    adjusted = cv2.add(image, brightness_offset)

    # Ajuste de contraste: multiplicar por factor
    adjusted = cv2.multiply(adjusted, contrast_alpha)

    # Asegurar que los valores estén en rango [0, 255]
    adjusted = np.clip(adjusted, 0, 255).astype(np.uint8)

    return adjusted
