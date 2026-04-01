r"""Herramienta visual para verificar que las coordenadas de template.json coinciden con la imagen real.

Uso:
    .\venv\Scripts\python.exe tools\calibrar_plantilla.py plantillas\cartilla30
    .\venv\Scripts\python.exe tools\calibrar_plantilla.py plantillas\cartilla100

Genera una imagen PNG con la rejilla del template superpuesta sobre la imagen de la cartilla.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

FIELD_TYPES = {
    "QTYPE_MCQ4": ["A", "B", "C", "D"],
    "QTYPE_MCQ5": ["A", "B", "C", "D", "E"],
}

COLOR_GRID = (0, 180, 0)
COLOR_CENTER = (0, 0, 255)
COLOR_BLOCK_RECT = (255, 120, 0)
COLOR_LABEL = (200, 50, 200)


def buscar_imagen_referencia(carpeta: Path) -> Path | None:
    for nombre in ("cartilla_referencia.png", "cartilla_referencia.jpg"):
        ruta = carpeta / nombre
        if ruta.is_file():
            return ruta
    for ext in (".jpg", ".jpeg", ".png"):
        for archivo in carpeta.iterdir():
            if archivo.suffix.lower() == ext and archivo.is_file():
                return archivo
    return None


FIELD_DIRECTIONS = {
    "QTYPE_INT": "vertical",
    "QTYPE_INT_FROM_1": "vertical",
    "QTYPE_MCQ4": "horizontal",
    "QTYPE_MCQ5": "horizontal",
    "QTYPE_MCQ4_RTL": "horizontal",
    "QTYPE_MCQ5_RTL": "horizontal",
}


def dibujar_rejilla(imagen_bgr: np.ndarray, template: dict) -> np.ndarray:
    page_w, page_h = template["pageDimensions"]
    global_bub_w, global_bub_h = template["bubbleDimensions"]
    vis = cv2.resize(imagen_bgr, (page_w, page_h), interpolation=cv2.INTER_AREA)

    for nombre_bloque, bloque in template["fieldBlocks"].items():
        ox, oy = bloque["origin"]
        b_gap = bloque["bubblesGap"]
        l_gap = bloque["labelsGap"]

        field_type = bloque.get("fieldType", "")
        valores = FIELD_TYPES.get(field_type, bloque.get("bubbleValues", []))
        n_opciones = len(valores)
        direction = FIELD_DIRECTIONS.get(field_type, "horizontal")

        blk_bub = bloque.get("bubbleDimensions")
        bub_w = blk_bub[0] if blk_bub else global_bub_w
        bub_h = blk_bub[1] if blk_bub else global_bub_h

        labels = bloque["fieldLabels"]
        etiquetas_expandidas = _expandir_labels(labels)
        n_preguntas = len(etiquetas_expandidas)

        if direction == "vertical":
            block_w = l_gap * (n_preguntas - 1) + bub_w
            block_h = b_gap * (n_opciones - 1) + bub_h
        else:
            block_w = b_gap * (n_opciones - 1) + bub_w
            block_h = l_gap * (n_preguntas - 1) + bub_h
        cv2.rectangle(vis, (ox, oy), (ox + block_w, oy + block_h), COLOR_BLOCK_RECT, 1)

        cv2.putText(
            vis, nombre_bloque,
            (ox, oy - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.4, COLOR_BLOCK_RECT, 1,
        )

        for qi in range(n_preguntas):
            label = etiquetas_expandidas[qi] if qi < len(etiquetas_expandidas) else f"?{qi}"

            for oi in range(n_opciones):
                if direction == "vertical":
                    x = ox + qi * l_gap
                    y = oy + oi * b_gap
                else:
                    x = ox + oi * b_gap
                    y = oy + qi * l_gap

                cv2.rectangle(vis, (x, y), (x + bub_w, y + bub_h), COLOR_GRID, 1)
                cx, cy = x + bub_w // 2, y + bub_h // 2
                cv2.circle(vis, (cx, cy), 2, COLOR_CENTER, -1)

            if direction == "vertical":
                lx = ox + qi * l_gap
                cv2.putText(
                    vis, label,
                    (lx + bub_w // 2 - 6, max(0, oy - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.3, COLOR_LABEL, 1,
                )
            else:
                ly = oy + qi * l_gap
                cv2.putText(
                    vis, label,
                    (max(0, ox - 36), ly + bub_h // 2 + 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.3, COLOR_LABEL, 1,
                )

    return vis


def _expandir_labels(labels: list[str]) -> list[str]:
    resultado = []
    for s in labels:
        if ".." in s:
            prefijo = ""
            cuerpo = s
            for i, c in enumerate(s):
                if c.isdigit():
                    prefijo = s[:i]
                    cuerpo = s[i:]
                    break
            partes = cuerpo.split("..")
            inicio = int(partes[0])
            fin = int(partes[1])
            resultado.extend(f"{prefijo}{n}" for n in range(inicio, fin + 1))
        else:
            resultado.append(s)
    return resultado


def main() -> None:
    if len(sys.argv) < 2:
        print("Uso: python tools/calibrar_plantilla.py <carpeta_plantilla>")
        print("Ejemplo: python tools/calibrar_plantilla.py plantillas/cartilla30")
        sys.exit(1)

    carpeta = Path(sys.argv[1]).resolve()
    template_path = carpeta / "template.json"
    if not template_path.is_file():
        print(f"No existe template.json en: {carpeta}")
        sys.exit(1)

    template = json.loads(template_path.read_text(encoding="utf-8"))

    imagen_path = buscar_imagen_referencia(carpeta)
    if imagen_path is None:
        print(f"No se encontro imagen de referencia en: {carpeta}")
        sys.exit(1)

    print(f"Plantilla: {template_path}")
    print(f"Imagen:    {imagen_path}")

    imagen = cv2.imread(str(imagen_path))
    if imagen is None:
        print(f"No se pudo leer la imagen: {imagen_path}")
        sys.exit(1)

    vis = dibujar_rejilla(imagen, template)

    salida = carpeta / "calibracion_visual.png"
    cv2.imwrite(str(salida), vis)
    print(f"Guardado:  {salida}")

    page_w, page_h = template["pageDimensions"]
    print(f"pageDimensions: {page_w}x{page_h}")
    print(f"bubbleDimensions: {template['bubbleDimensions']}")
    for nombre, bloque in template["fieldBlocks"].items():
        labels = _expandir_labels(bloque["fieldLabels"])
        print(f"  {nombre}: origin={bloque['origin']}, gap={bloque['bubblesGap']}/{bloque['labelsGap']}, preguntas={len(labels)}")


if __name__ == "__main__":
    main()
