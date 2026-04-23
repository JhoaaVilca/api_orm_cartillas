"""Generacion de imagen de revision con circulos verde/rojo sobre la cartilla."""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
import re

import cv2
import numpy as np

from zipdetector.configuracion import (
    DIAS_RETENCION_DEBUG,
    RUTA_PLANTILLAS,
    RUTA_UPLOADS_DEBUG,
)

logger = logging.getLogger("zipdetector")

FIELD_TYPES = {
    "QTYPE_MCQ4": {"values": ["A", "B", "C", "D"], "direction": "horizontal"},
    "QTYPE_MCQ5": {"values": ["A", "B", "C", "D", "E"], "direction": "horizontal"},
    "QTYPE_INT": {
        "values": ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"],
        "direction": "vertical",
    },
    "QTYPE_INT_FROM_1": {
        "values": ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
        "direction": "vertical",
    },
}

VERDE_BGR = (0, 200, 0)
VERDE_BORDE_BGR = (0, 150, 0)
ROJO_BGR = (0, 0, 220)
ROJO_BORDE_BGR = (0, 0, 160)
ALPHA = 0.45


def _extraer_valores_detectados(detectada: str) -> list[str]:
    """Normaliza respuestas detectadas a tokens A-E.

    Soporta entradas como:
    - "C"
    - "A,C"
    - "a|c"
    - "A C"
    - "AC" (sin separador)
    """
    texto = (detectada or "").strip().upper()
    if not texto:
        return []
    return re.findall(r"[A-E]", texto)


def _expandir_labels(labels: list[str]) -> list[str]:
    resultado = []
    for s in labels:
        if ".." not in s:
            resultado.append(s)
            continue
        prefijo = ""
        cuerpo = s
        for i, c in enumerate(s):
            if c.isdigit():
                prefijo = s[:i]
                cuerpo = s[i:]
                break
        partes = cuerpo.split("..")
        resultado.extend(f"{prefijo}{n}" for n in range(int(partes[0]), int(partes[1]) + 1))
    return resultado


def _construir_mapa_burbujas(modelo: str) -> tuple[dict[str, tuple[int, int, int]], list[int]]:
    """Retorna (mapa_burbujas, pageDimensions).

    mapa_burbujas: {"q1_A": (cx, cy, radio), ...}
    """
    template_path = RUTA_PLANTILLAS / modelo / "template.json"
    if not template_path.is_file():
        return {}, [1600, 2200]

    template = json.loads(template_path.read_text(encoding="utf-8"))
    page_dims = template["pageDimensions"]
    global_bub_w, global_bub_h = template["bubbleDimensions"]

    mapa: dict[str, tuple[int, int, int]] = {}
    for bloque in template["fieldBlocks"].values():
        ox, oy = bloque["origin"]
        b_gap = bloque["bubblesGap"]
        l_gap = bloque["labelsGap"]
        field_type = bloque.get("fieldType", "")
        ft_info = FIELD_TYPES.get(field_type)
        valores = ft_info["values"] if ft_info else bloque.get("bubbleValues", [])
        direction = ft_info["direction"] if ft_info else "horizontal"
        etiquetas = _expandir_labels(bloque["fieldLabels"])

        blk_bub = bloque.get("bubbleDimensions")
        bub_w = blk_bub[0] if blk_bub else global_bub_w
        bub_h = blk_bub[1] if blk_bub else global_bub_h
        radio = min(bub_w, bub_h) // 2

        for qi, label in enumerate(etiquetas):
            for vi, valor in enumerate(valores):
                if direction == "vertical":
                    x = ox + qi * l_gap + bub_w // 2
                    y = oy + vi * b_gap + bub_h // 2
                else:
                    x = ox + vi * b_gap + bub_w // 2
                    y = oy + qi * l_gap + bub_h // 2
                mapa[f"{label}_{valor}"] = (x, y, radio)

    return mapa, page_dims


def generar_imagen_revision(
    contenido_imagen: bytes,
    modelo: str,
    respuestas: list[dict],
    dni: str | None = None,
    debug_positions: dict[str, dict[str, Any]] | None = None,
    aligned_image: bytes | None = None,
) -> bytes | None:
    """Genera PNG con circulos verde (correcta) / rojo (incorrecta/invalida), DNI azul y puntos debug.
    Además marca los puntos de detección reales (debug) para verificar alineación.
    Cada dict en respuestas debe tener: numero, detectada, marca.
    marca: "C" = correcta (verde), "X" = incorrecta (rojo), "I" = invalida (rojo).

    Si se proporciona aligned_image (PNG de la imagen alineada), se usa en lugar de
    la imagen original para que las marcas coincidan con las coordenadas del template.
    """
    mapa, page_dims = _construir_mapa_burbujas(modelo)
    if not mapa:
        return None

    # Preferir la imagen alineada si está disponible
    src_bytes = aligned_image if aligned_image else contenido_imagen
    arr = np.frombuffer(src_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return None

    img = cv2.resize(img, (page_dims[0], page_dims[1]), interpolation=cv2.INTER_AREA)
    overlay = img.copy()

    for resp in respuestas:
        detectada = resp.get("detectada") or ""
        marca = resp.get("marca") or ""
        if not detectada or marca not in ("C", "X", "I"):
            continue

        numero = resp["numero"]
        label = f"q{numero}"
        es_verde = marca == "C"
        color_relleno = VERDE_BGR if es_verde else ROJO_BGR
        color_borde = VERDE_BORDE_BGR if es_verde else ROJO_BORDE_BGR

        for letra in _extraer_valores_detectados(detectada):
            clave = f"{label}_{letra}"
            pos = mapa.get(clave)
            if pos is None:
                continue
            cx, cy, radio = pos
            cv2.circle(overlay, (cx, cy), radio, color_relleno, -1)
            cv2.circle(img, (cx, cy), radio, color_borde, 2)

    if dni:
        color_dni_relleno = (100, 150, 230)
        color_dni_borde = (70, 100, 180)
        for idx, digito in enumerate(dni):
            if not digito.isdigit():
                continue
            clave = f"d{idx}_{digito}"
            pos = mapa.get(clave)
            if not pos:
                continue
            cx, cy, radio = pos
            cv2.circle(overlay, (cx, cy), radio, color_dni_relleno, -1)
            cv2.circle(img, (cx, cy), radio, color_dni_borde, 2)

    if debug_positions:
        for label, info in debug_positions.items():
            if not info:
                continue
            center = info.get("center")
            if not center or len(center) != 2:
                continue
            cx, cy = int(center[0]), int(center[1])
            cv2.circle(img, (cx, cy), 4, (0, 255, 255), -1)
            cv2.putText(
                img,
                label,
                (cx + 6, cy - 6),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                (0, 255, 255),
                1,
                cv2.LINE_AA,
            )

    cv2.addWeighted(overlay, ALPHA, img, 1 - ALPHA, 0, img)

    for resp in respuestas:
        detectada = resp.get("detectada") or ""
        marca = resp.get("marca") or ""
        if not detectada or marca not in ("C", "X", "I"):
            continue

        numero = resp["numero"]
        label = f"q{numero}"

        for letra in _extraer_valores_detectados(detectada):
            clave = f"{label}_{letra}"
            pos = mapa.get(clave)
            if pos is None:
                continue
            cx, cy, radio = pos
            cv2.putText(
                img, letra,
                (cx - 6, cy + 5),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA,
            )

    if debug_positions:
        for label, info in debug_positions.items():
            if not info:
                continue
            center = info.get("center")
            radius = info.get("radius")
            if center and isinstance(center, (tuple, list)):
                cx, cy = int(center[0]), int(center[1])
                r = int(radius or 10)
                cv2.circle(img, (cx, cy), r, (0, 255, 255), 2)
                cv2.putText(
                    img,
                    label,
                    (cx + r + 2, cy - 2),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.4,
                    (0, 255, 255),
                    1,
                    cv2.LINE_AA,
                )

    ok, buf = cv2.imencode(".png", img)
    if not ok:
        return None
    return buf.tobytes()


def guardar_imagen_debug(png_bytes: bytes, modelo: str) -> str:
    """Guarda la imagen en uploads/debug/ y retorna la ruta relativa desde uploads/."""
    RUTA_UPLOADS_DEBUG.mkdir(parents=True, exist_ok=True)

    template_path = RUTA_PLANTILLAS / modelo / "template.json"
    num_preguntas = 0
    if template_path.is_file():
        data = json.loads(template_path.read_text(encoding="utf-8"))
        for col in data.get("outputColumns", []):
            if not col.startswith("q"):
                continue
            if ".." in col:
                parts = col.replace("q", "").split("..")
                num_preguntas = max(num_preguntas, int(parts[1]))

    ahora = datetime.now()
    nombre = f"{num_preguntas}_{ahora.strftime('%Y%m%d')}_{ahora.strftime('%H%M%S')}.png"
    ruta = RUTA_UPLOADS_DEBUG / nombre
    ruta.write_bytes(png_bytes)
    return f"debug/{nombre}"


def limpiar_debug_antiguos(dias: int = DIAS_RETENCION_DEBUG) -> int:
    """Elimina archivos en uploads/debug/ con mas de N dias de antiguedad. Retorna cantidad eliminada."""
    if not RUTA_UPLOADS_DEBUG.is_dir():
        return 0

    limite = time.time() - dias * 86400
    eliminados = 0
    for archivo in RUTA_UPLOADS_DEBUG.iterdir():
        if archivo.is_file() and archivo.stat().st_mtime < limite:
            archivo.unlink(missing_ok=True)
            eliminados += 1

    if eliminados > 0:
        logger.info("Limpieza debug: %d archivos eliminados (>%d dias)", eliminados, dias)
    return eliminados
