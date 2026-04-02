"""
Corrección de iluminación para fotos de celular.

Elimina sombras parciales y normaliza el brillo de la imagen
usando la técnica de sustracción de fondo por dilatación + medianBlur.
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

    def __str__(self):
        return f"IlluminationCorrection(k={self.kernel_size}, b={self.blur_size})"

    def apply_filter(self, image, _file_path):
        if image is None:
            return image

        logger.debug("IlluminationCorrection: aplicando corrección de sombras")
        corrected = corregir_iluminacion(
            image,
            kernel_size=self.kernel_size,
            blur_size=self.blur_size,
        )
        return corrected


def corregir_iluminacion(
    gray: np.ndarray,
    kernel_size: int = 7,
    blur_size: int = 21,
) -> np.ndarray:
    """Elimina sombras y normaliza iluminación.

    Pasos:
    1. Dilatar la imagen para obtener el fondo (sin marcas de lápiz)
    2. MedianBlur para suavizar el fondo estimado
    3. Restar fondo de la imagen original → solo quedan las marcas
    4. Normalizar al rango completo [0, 255]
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

    return result
