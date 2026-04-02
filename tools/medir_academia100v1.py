r"""Mide las coordenadas de burbujas en plantilla_academia100v1.png y genera template.json + config.json.

Detecta:
  - 100 preguntas MCQ (4 columnas x 25 filas, opciones A-E) en la mitad derecha
  - DNI del alumno (8 columnas x 10 filas, digitos 0-9) en la mitad izquierda

Ejecutar:
  .\venv\Scripts\python.exe tools\medir_academia100v1.py

Luego verificar con:
  .\venv\Scripts\python.exe tools\calibrar_plantilla.py plantillas\academia100v1
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
CARPETA = RAIZ / "plantillas" / "academia100v1"
IMG = CARPETA / "plantilla_academia100v1.png"
OUT_TEMPLATE = CARPETA / "template.json"
OUT_CONFIG = CARPETA / "config.json"


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def cluster_1d(valores: list[float], tolerancia: float) -> list[list[float]]:
    """Agrupa valores 1-D cercanos."""
    if not valores:
        return []
    vals = sorted(valores)
    clusters: list[list[float]] = [[vals[0]]]
    for v in vals[1:]:
        if abs(v - np.mean(clusters[-1])) < tolerancia:
            clusters[-1].append(v)
        else:
            clusters.append([v])
    return clusters


def mediana_gap(valores: list[float]) -> float:
    vals = sorted(valores)
    gaps = [vals[i + 1] - vals[i] for i in range(len(vals) - 1)]
    return float(np.median(gaps)) if gaps else 0.0


def detectar_circulos_contornos(
    gray: np.ndarray,
    roi: tuple[int, int, int, int],
    area_min: float = 100,
    area_max: float = 5000,
    circularidad_min: float = 0.55,
) -> list[tuple[float, float, float]]:
    """Detecta circulos usando contornos + filtro circularidad.
    Retorna lista de (cx_abs, cy_abs, radio_equiv).
    """
    x1, y1, x2, y2 = roi
    sub = gray[y1:y2, x1:x2].copy()

    blur = cv2.GaussianBlur(sub, (5, 5), 0)
    thresh = cv2.adaptiveThreshold(
        blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV, 15, 5,
    )
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel, iterations=1)

    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    circulos: list[tuple[float, float, float]] = []
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < area_min or area > area_max:
            continue
        perimetro = cv2.arcLength(cnt, True)
        if perimetro == 0:
            continue
        circ = 4 * np.pi * area / (perimetro * perimetro)
        if circ < circularidad_min:
            continue
        M = cv2.moments(cnt)
        if M["m00"] == 0:
            continue
        cx = M["m10"] / M["m00"] + x1
        cy = M["m01"] / M["m00"] + y1
        r = np.sqrt(area / np.pi)
        circulos.append((cx, cy, r))

    return circulos


# ---------------------------------------------------------------------------
# Medicion MCQ
# ---------------------------------------------------------------------------

def medir_mcq(gray: np.ndarray, w: int, h: int, vis: np.ndarray) -> dict:
    x_cut = int(w * 0.38)
    y_top = int(h * 0.24)
    y_bot = int(h * 0.98)
    roi = (x_cut, y_top, w, y_bot)

    pts = detectar_circulos_contornos(gray, roi, area_min=80, area_max=2500, circularidad_min=0.55)
    print(f"[MCQ] Circulos brutos: {len(pts)}")

    if len(pts) < 50:
        print("  AVISO: muy pocos circulos")
        return _mcq_fallback(w, h)

    # Filtrar por radio cercano a la mediana
    all_r = [p[2] for p in pts]
    r_med = float(np.median(all_r))
    r_tol = r_med * 0.5
    pts = [p for p in pts if abs(p[2] - r_med) < r_tol]
    print(f"[MCQ] Tras filtro radio (med={r_med:.1f}): {len(pts)}")

    all_r = [p[2] for p in pts]
    r_med = float(np.median(all_r))
    bub_dim = max(int(round(r_med * 2 * 0.85)), 10)

    for p in pts:
        cv2.circle(vis, (int(p[0]), int(p[1])), int(p[2]), (0, 255, 0), 1)

    # Cluster Y -> filas
    tol_y = r_med * 2.5
    row_cl = cluster_1d([p[1] for p in pts], tol_y)
    row_cl = [cl for cl in row_cl if len(cl) >= 10]
    row_cl.sort(key=lambda cl: np.mean(cl))
    row_y = [float(np.mean(cl)) for cl in row_cl]
    print(f"[MCQ] Filas: {len(row_y)} (esperadas: 25)")

    # Asignar puntos a filas
    rp: dict[int, list[tuple[float, float, float]]] = defaultdict(list)
    for p in pts:
        bi = int(np.argmin([abs(p[1] - ym) for ym in row_y]))
        if abs(p[1] - row_y[bi]) < tol_y:
            rp[bi].append(p)

    # Separar sub-grupos de 5 opciones
    all_opt_gaps: list[float] = []
    all_col_first: list[list[float]] = []

    for ri in sorted(rp.keys()):
        xs = sorted([p[0] for p in rp[ri]])
        if len(xs) < 10:
            continue
        gaps_x = [xs[i + 1] - xs[i] for i in range(len(xs) - 1)]
        small_half = sorted(gaps_x)[: len(gaps_x) // 2 + 1]
        small_med = float(np.median(small_half))
        thr = small_med * 2.0

        subs: list[list[float]] = [[xs[0]]]
        for i, g in enumerate(gaps_x):
            if g > thr:
                subs.append([xs[i + 1]])
            else:
                subs[-1].append(xs[i + 1])

        for sg in subs:
            if len(sg) == 5:
                for j in range(4):
                    all_opt_gaps.append(sg[j + 1] - sg[j])
        if len(subs) >= 4:
            all_col_first.append([sg[0] for sg in subs[:4]])

    bubbles_gap = int(round(float(np.median(all_opt_gaps)))) if all_opt_gaps else int(round(bub_dim * 1.5))
    print(f"[MCQ] bubblesGap: {bubbles_gap}")

    if len(row_y) >= 2:
        rg = [row_y[i + 1] - row_y[i] for i in range(len(row_y) - 1)]
        mrg = float(np.median(rg))
        good = [g for g in rg if abs(g - mrg) < mrg * 0.4]
        labels_gap = int(round(float(np.median(good)))) if good else int(round(mrg))
    else:
        labels_gap = bubbles_gap
    print(f"[MCQ] labelsGap: {labels_gap}")

    origins_x: list[int] = []
    if all_col_first:
        for ci in range(4):
            vals = [s[ci] for s in all_col_first if ci < len(s)]
            if vals:
                origins_x.append(int(round(float(np.median(vals)) - bub_dim / 2)))
    while len(origins_x) < 4:
        if len(origins_x) >= 2:
            origins_x.append(origins_x[-1] + (origins_x[-1] - origins_x[-2]))
        else:
            origins_x.append(int(w * (0.45 + 0.13 * len(origins_x))))

    oy = int(round(row_y[0] - bub_dim / 2)) if row_y else int(h * 0.30)
    print(f"[MCQ] origins_x={origins_x}, oy={oy}, bub={bub_dim}")

    return {
        "bub_dim": bub_dim, "bubbles_gap": bubbles_gap, "labels_gap": labels_gap,
        "origins_x": origins_x[:4], "origin_y": oy,
        "radius_median": r_med, "n_rows": len(row_y),
    }


def _mcq_fallback(w, h):
    return {
        "bub_dim": 30, "bubbles_gap": 60, "labels_gap": 60,
        "origins_x": [int(w * 0.45), int(w * 0.57), int(w * 0.69), int(w * 0.81)],
        "origin_y": int(h * 0.30), "radius_median": 15.0, "n_rows": 0,
    }


# ---------------------------------------------------------------------------
# Medicion DNI
# ---------------------------------------------------------------------------

def medir_dni(gray: np.ndarray, w: int, h: int, vis: np.ndarray) -> dict:
    x1 = int(w * 0.10)
    x2 = int(w * 0.42)
    y1 = int(h * 0.40)
    y2 = int(h * 0.92)
    roi = (x1, y1, x2, y2)

    pts = detectar_circulos_contornos(gray, roi, area_min=50, area_max=2000, circularidad_min=0.50)
    print(f"\n[DNI] Circulos brutos: {len(pts)}")

    if len(pts) < 20:
        return _dni_fallback(w, h)

    all_r = [p[2] for p in pts]
    r_med = float(np.median(all_r))
    r_tol = r_med * 0.5
    pts = [p for p in pts if abs(p[2] - r_med) < r_tol]
    print(f"[DNI] Tras filtro radio (med={r_med:.1f}): {len(pts)}")

    all_r = [p[2] for p in pts]
    r_med = float(np.median(all_r))
    bub_dim = max(int(round(r_med * 2 * 0.85)), 8)

    for p in pts:
        cv2.circle(vis, (int(p[0]), int(p[1])), int(p[2]), (255, 0, 0), 1)

    tol = r_med * 2.0

    x_cl = cluster_1d([p[0] for p in pts], tol)
    x_cl = [cl for cl in x_cl if len(cl) >= 5]
    x_cl.sort(key=lambda cl: np.mean(cl))
    col_x = [float(np.mean(cl)) for cl in x_cl]
    print(f"[DNI] Columnas: {len(col_x)} (esperadas: 8)")

    y_cl = cluster_1d([p[1] for p in pts], tol)
    y_cl = [cl for cl in y_cl if len(cl) >= 4]
    y_cl.sort(key=lambda cl: np.mean(cl))
    row_y = [float(np.mean(cl)) for cl in y_cl]
    print(f"[DNI] Filas: {len(row_y)} (esperadas: 10)")

    bubbles_gap = int(round(mediana_gap(row_y))) if len(row_y) >= 2 else 40
    labels_gap = int(round(mediana_gap(col_x))) if len(col_x) >= 2 else 40

    ox = int(round(col_x[0] - bub_dim / 2)) if col_x else int(w * 0.15)
    oy = int(round(row_y[0] - bub_dim / 2)) if row_y else int(h * 0.50)

    print(f"[DNI] bub={bub_dim} bGap={bubbles_gap} lGap={labels_gap} origin=({ox},{oy})")
    return {
        "bub_dim": bub_dim, "bubbles_gap": bubbles_gap, "labels_gap": labels_gap,
        "origin_x": ox, "origin_y": oy, "radius_median": r_med,
        "n_cols": len(col_x), "n_rows": len(row_y),
    }


def _dni_fallback(w, h):
    return {
        "bub_dim": 25, "bubbles_gap": 40, "labels_gap": 40,
        "origin_x": int(w * 0.15), "origin_y": int(h * 0.50),
        "radius_median": 12.0, "n_cols": 0, "n_rows": 0,
    }


# ---------------------------------------------------------------------------
# Generacion
# ---------------------------------------------------------------------------

def generar_template(mcq: dict, dni: dict, w: int, h: int) -> dict:
    tpl = {
        "pageDimensions": [w, h],
        "bubbleDimensions": [mcq["bub_dim"], mcq["bub_dim"]],
        "outputColumns": ["q1..100", "d0..7"],
        "preProcessors": [],
        "fieldBlocks": {},
    }
    for ci, (name, labels) in enumerate([
        ("MCQ_Col1_Q1_25", "q1..25"), ("MCQ_Col2_Q26_50", "q26..50"),
        ("MCQ_Col3_Q51_75", "q51..75"), ("MCQ_Col4_Q76_100", "q76..100"),
    ]):
        ox = mcq["origins_x"][ci] if ci < len(mcq["origins_x"]) else 0
        tpl["fieldBlocks"][name] = {
            "fieldType": "QTYPE_MCQ5",
            "fieldLabels": [labels],
            "origin": [ox, mcq["origin_y"]],
            "bubblesGap": mcq["bubbles_gap"],
            "labelsGap": mcq["labels_gap"],
        }
    tpl["fieldBlocks"]["DNI_Digits"] = {
        "fieldType": "QTYPE_INT",
        "direction": "vertical",
        "fieldLabels": ["d0..7"],
        "bubbleDimensions": [dni["bub_dim"], dni["bub_dim"]],
        "origin": [dni["origin_x"], dni["origin_y"]],
        "bubblesGap": dni["bubbles_gap"],
        "labelsGap": dni["labels_gap"],
    }
    return tpl


def generar_config(w: int, h: int) -> dict:
    ratio = w / h
    proc_w = 1200
    proc_h = int(round(proc_w / ratio))
    return {
        "dimensions": {"display_width": w, "display_height": h,
                       "processing_width": proc_w, "processing_height": proc_h},
        "outputs": {"show_image_level": 4, "save_image_level": 0,
                    "save_detections": True, "filter_out_multimarked_files": False},
        "threshold_params": {"PAGE_TYPE_FOR_THRESHOLD": "white"},
    }


def main() -> None:
    img = cv2.imread(str(IMG))
    if img is None:
        raise SystemExit(f"No se puede leer: {IMG}")
    h, w = img.shape[:2]
    print(f"Imagen: {IMG.name}  {w}x{h}")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    vis = img.copy()

    mcq = medir_mcq(gray, w, h, vis)
    dni = medir_dni(gray, w, h, vis)

    template = generar_template(mcq, dni, w, h)
    config = generar_config(w, h)

    OUT_TEMPLATE.write_text(json.dumps(template, indent=2), encoding="utf-8")
    OUT_CONFIG.write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"\nEscrito: {OUT_TEMPLATE}")
    print(f"Escrito: {OUT_CONFIG}")

    print(f"\n{'='*60}")
    print("RESUMEN")
    print(f"{'='*60}")
    print(f"pageDimensions: [{w}, {h}]")
    print(f"MCQ bub={mcq['bub_dim']} bGap={mcq['bubbles_gap']} lGap={mcq['labels_gap']} filas={mcq['n_rows']}")
    print(f"MCQ origins_x={mcq['origins_x']}  oy={mcq['origin_y']}")
    print(f"DNI bub={dni['bub_dim']} bGap={dni['bubbles_gap']} lGap={dni['labels_gap']}")
    print(f"DNI origin=({dni['origin_x']},{dni['origin_y']}) cols={dni['n_cols']} rows={dni['n_rows']}")

    salida = CARPETA / "diagnostico_medicion.png"
    cv2.imwrite(str(salida), vis)
    print(f"\nDiagnostico: {salida}")
    print(f"Verificar: .\\venv\\Scripts\\python.exe tools\\calibrar_plantilla.py plantillas\\academia100v1")


if __name__ == "__main__":
    main()
