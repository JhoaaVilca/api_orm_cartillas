r"""Recalibra plantillas/academia100/template.json midiendo academia100.jpg (nativo).

Ejecutar tras cambiar el escaneo de referencia:
  .\venv\Scripts\python.exe tools\medir_academia100.py

Metodologia:
  1. HoughCircles para detectar centros de burbujas en la zona de respuestas
  2. Cluster por Y para identificar las 25 filas
  3. Boundaries fijos de X para asignar circulos a las 4 columnas
  4. Estadisticas robustas (medianas) sobre filas con 5 circulos exactos
  5. labelsGap = span_total_Y / 24
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
IMG = RAIZ / "plantillas/academia100/academia100.jpg"
OUT = RAIZ / "plantillas/academia100/template.json"

COL_BOUNDARIES = [7432, 8540, 9648]


def _col_de(cx: float) -> int:
    for i, b in enumerate(COL_BOUNDARIES):
        if cx < b:
            return i
    return 3


def main() -> None:
    img = cv2.imread(str(IMG))
    if img is None:
        raise SystemExit(f"No se lee {IMG}")
    h, w = img.shape[:2]

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    x_cut = int(w * 0.50)
    roi = gray[:, x_cut:]
    blur = cv2.medianBlur(roi, 5)

    circles = cv2.HoughCircles(
        blur, cv2.HOUGH_GRADIENT, dp=1, minDist=35,
        param1=70, param2=25, minRadius=18, maxRadius=75,
    )
    if circles is None:
        raise SystemExit("HoughCircles no detecto circulos")

    circles = np.uint16(np.around(circles))
    pts = [(int(c[0]) + x_cut, int(c[1]), int(c[2])) for c in circles[0]]

    y_min_f, y_max_f = int(h * 0.35), int(h * 0.98)
    pts = [p for p in pts if y_min_f < p[1] < y_max_f and p[0] > x_cut]
    print(f"Circulos en zona de respuestas: {len(pts)}")

    pts_by_y = sorted(pts, key=lambda p: p[1])
    row_clusters: list[list[tuple[int, int, int]]] = []
    cur = [pts_by_y[0]]
    for p in pts_by_y[1:]:
        if abs(p[1] - np.mean([c[1] for c in cur])) < 55:
            cur.append(p)
        else:
            row_clusters.append(cur)
            cur = [p]
    row_clusters.append(cur)

    rows = [(float(np.mean([p[1] for p in cl])), cl)
            for cl in row_clusters if len(cl) >= 10]
    rows.sort(key=lambda r: r[0])
    print(f"Filas validas: {len(rows)}")

    if len(rows) != 25:
        print(f"  AVISO: se esperaban 25 filas, se encontraron {len(rows)}")

    col_option_centers: dict[int, dict[int, list[float]]] = {
        ci: defaultdict(list) for ci in range(4)
    }
    all_radii: list[float] = []
    all_row_ys: list[float] = [y for y, _ in rows]

    for _, cl in rows:
        by_col: dict[int, list[tuple[int, int, int]]] = defaultdict(list)
        for p in cl:
            by_col[_col_de(p[0])].append(p)

        for ci in range(4):
            cpts = sorted(by_col[ci], key=lambda p: p[0])
            all_radii.extend(p[2] for p in cpts)
            if len(cpts) == 5:
                for oi in range(5):
                    col_option_centers[ci][oi].append(cpts[oi][0])

    r_med = float(np.median(all_radii)) if all_radii else 54.0
    bub_dim = int(round(r_med * 2 * 0.78))

    intra_gaps: list[float] = []
    for ci in range(4):
        for oi in range(4):
            a_list = col_option_centers[ci][oi]
            b_list = col_option_centers[ci][oi + 1]
            for xa, xb in zip(a_list, b_list):
                g = xb - xa
                if 100 < g < 280:
                    intra_gaps.append(g)

    bubbles_gap = int(round(float(np.median(intra_gaps)))) if intra_gaps else 186
    labels_gap = int(round((all_row_ys[-1] - all_row_ys[0]) / 24)) if len(all_row_ys) >= 25 else 176
    oy = int(round(all_row_ys[0] - bub_dim / 2))

    origins_x: list[int] = []
    for ci in range(4):
        a_centers = col_option_centers[ci][0]
        if a_centers:
            cx = float(np.median(a_centers))
        else:
            cx = float(COL_BOUNDARIES[ci - 1] + 50) if ci > 0 else 6500.0
        origins_x.append(int(round(cx - bub_dim / 2)))

    tpl = {
        "pageDimensions": [w, h],
        "bubbleDimensions": [bub_dim, bub_dim],
        "outputColumns": ["q1..100"],
        "preProcessors": [],
        "fieldBlocks": {},
    }

    col_defs = [
        ("MCQ_Col1_Q1_25", "q1..25"),
        ("MCQ_Col2_Q26_50", "q26..50"),
        ("MCQ_Col3_Q51_75", "q51..75"),
        ("MCQ_Col4_Q76_100", "q76..100"),
    ]
    for ci, (name, labels) in enumerate(col_defs):
        tpl["fieldBlocks"][name] = {
            "fieldType": "QTYPE_MCQ5",
            "fieldLabels": [labels],
            "origin": [origins_x[ci], oy],
            "bubblesGap": bubbles_gap,
            "labelsGap": labels_gap,
        }

    OUT.write_text(json.dumps(tpl, indent=2), encoding="utf-8")

    print(f"pageDimensions: [{w}, {h}]")
    print(f"bubbleDimensions: [{bub_dim}, {bub_dim}]")
    print(f"bubblesGap: {bubbles_gap}  labelsGap: {labels_gap}")
    print(f"origins_x: {origins_x}  origin_y: {oy}")
    print(f"radio mediana: {r_med:.1f}")

    last_y = oy + 24 * labels_gap + bub_dim
    print(f"Grid bottom: {last_y}  imagen_h: {h}  margen: {h - last_y}")
    print(f"Escrito: {OUT}")


if __name__ == "__main__":
    main()
