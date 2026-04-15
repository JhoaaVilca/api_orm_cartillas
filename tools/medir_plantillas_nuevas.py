r"""Mide coordenadas de burbujas en plantillas nuevas (academia20, academia50, academia100v2).

Detecta circulos por contornos, agrupa en bloques, calcula origin/gaps, y
genera template.json + config.json para cada plantilla.

Ejecutar:
    .\venv\Scripts\python.exe tools\medir_plantillas_nuevas.py plantillas\academia20
    .\venv\Scripts\python.exe tools\medir_plantillas_nuevas.py plantillas\academia50
    .\venv\Scripts\python.exe tools\medir_plantillas_nuevas.py plantillas\academia100v2

Verificar:
    .\venv\Scripts\python.exe tools\calibrar_plantilla.py plantillas\<nombre>
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Utilidades de deteccion (reutilizadas de medir_academia100v1.py)
# ---------------------------------------------------------------------------

def cluster_1d(valores: list[float], tolerancia: float) -> list[list[float]]:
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


def detectar_circulos(
    gray: np.ndarray,
    roi: tuple[int, int, int, int] | None = None,
    area_min: float = 100,
    area_max: float = 5000,
    circularidad_min: float = 0.55,
) -> list[tuple[float, float, float]]:
    if roi:
        x1, y1, x2, y2 = roi
        sub = gray[y1:y2, x1:x2].copy()
    else:
        x1, y1 = 0, 0
        sub = gray.copy()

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


def filtrar_por_radio(pts: list[tuple[float, float, float]], factor: float = 0.45):
    if not pts:
        return pts, 0.0
    radios = [p[2] for p in pts]
    r_med = float(np.median(radios))
    tol = r_med * factor
    filtrados = [p for p in pts if abs(p[2] - r_med) < tol]
    return filtrados, r_med


# ---------------------------------------------------------------------------
# Agrupacion de burbujas en bloques MCQ
# ---------------------------------------------------------------------------

def agrupar_en_bloques(
    pts: list[tuple[float, float, float]],
    r_med: float,
) -> list[dict]:
    """Detecta bloques MCQ agrupando sub-grupos de ~5 opciones por fila.

    Estrategia:
      1. Clusterizar Y -> filas
      2. En cada fila, ordenar X e identificar sub-grupos de ~5 (una pregunta)
      3. Clusterizar las X del primer circulo de cada sub-grupo -> columnas MCQ
      4. Para cada columna MCQ, calcular origin, bubblesGap, labelsGap
    """
    if not pts:
        return []

    tol_y = r_med * 2.5

    # --- Paso 1: filas ---
    row_cl = cluster_1d([p[1] for p in pts], tol_y)
    row_cl = [cl for cl in row_cl if len(cl) >= 3]
    row_cl.sort(key=lambda cl: np.mean(cl))
    row_y = [float(np.mean(cl)) for cl in row_cl]

    if not row_y:
        return []

    rp: dict[int, list[tuple[float, float, float]]] = defaultdict(list)
    for p in pts:
        dists = [abs(p[1] - ym) for ym in row_y]
        bi = int(np.argmin(dists))
        if dists[bi] < tol_y:
            rp[bi].append(p)

    # --- Paso 2: sub-grupos de opciones por fila ---
    all_option_groups: list[dict] = []

    for ri in sorted(rp.keys()):
        row_pts = sorted(rp[ri], key=lambda p: p[0])
        if len(row_pts) < 4:
            continue

        xs = [p[0] for p in row_pts]
        gaps = [xs[i + 1] - xs[i] for i in range(len(xs) - 1)]
        if not gaps:
            continue

        small_half = sorted(gaps)[:max(1, len(gaps) * 2 // 3 + 1)]
        small_med = float(np.median(small_half))
        sep_threshold = small_med * 2.0

        subs: list[list[float]] = [[xs[0]]]
        for i, g in enumerate(gaps):
            if g > sep_threshold:
                subs.append([xs[i + 1]])
            else:
                subs[-1].append(xs[i + 1])

        for sg in subs:
            if 4 <= len(sg) <= 6:
                sg_gaps = [sg[j + 1] - sg[j] for j in range(len(sg) - 1)]
                all_option_groups.append({
                    "first_x": sg[0],
                    "bubbles_gap": float(np.median(sg_gaps)),
                    "row_idx": ri,
                    "n_opts": len(sg),
                })

    if not all_option_groups:
        return []

    # --- Paso 3: clusterizar first_x -> columnas MCQ ---
    first_xs = [g["first_x"] for g in all_option_groups]
    col_tol = r_med * 4.0
    col_cl = cluster_1d(first_xs, col_tol)
    col_cl.sort(key=lambda cl: np.mean(cl))

    # --- Paso 4: identificar zonas (separadas por saltos grandes en Y) ---
    row_gaps = [row_y[i + 1] - row_y[i] for i in range(len(row_y) - 1)]
    if row_gaps:
        med_row_gap = float(np.median(row_gaps))
        zone_threshold = med_row_gap * 1.8
    else:
        zone_threshold = float("inf")

    zone_boundaries: list[float] = []
    for i, g in enumerate(row_gaps):
        if g > zone_threshold:
            zone_boundaries.append((row_y[i] + row_y[i + 1]) / 2.0)

    def zone_of(y: float) -> int:
        for zi, zb in enumerate(zone_boundaries):
            if y < zb:
                return zi
        return len(zone_boundaries)

    # --- Paso 5: construir bloques (una columna MCQ por zona) ---
    bloques: list[dict] = []

    for col_vals in col_cl:
        col_center = float(np.mean(col_vals))

        col_groups = [g for g in all_option_groups
                      if abs(g["first_x"] - col_center) < col_tol]
        if len(col_groups) < 3:
            continue

        by_zone: dict[int, list[dict]] = defaultdict(list)
        for g in col_groups:
            ry = row_y[g["row_idx"]]
            z = zone_of(ry)
            by_zone[z].append(g)

        for z in sorted(by_zone.keys()):
            zg = by_zone[z]
            if len(zg) < 3:
                continue

            origin_x = int(round(float(np.median([g["first_x"] for g in zg]))))
            bubbles_gap = int(round(float(np.median([g["bubbles_gap"] for g in zg]))))

            z_row_idxs = sorted(set(g["row_idx"] for g in zg))
            z_row_ys = [row_y[ri] for ri in z_row_idxs]

            if len(z_row_ys) >= 2:
                rg = [z_row_ys[i + 1] - z_row_ys[i] for i in range(len(z_row_ys) - 1)]
                mrg = float(np.median(rg))
                good = [g_ for g_ in rg if abs(g_ - mrg) < mrg * 0.5]
                labels_gap = int(round(float(np.median(good)))) if good else int(round(mrg))
            else:
                labels_gap = bubbles_gap

            origin_y = int(round(z_row_ys[0]))
            n_opts = max(g["n_opts"] for g in zg)
            n_rows = len(z_row_ys)

            bloques.append({
                "origin_x": origin_x,
                "origin_y": origin_y,
                "bubblesGap": bubbles_gap,
                "labelsGap": labels_gap,
                "n_opts": n_opts,
                "n_rows": n_rows,
            })

    bloques.sort(key=lambda b: (b["origin_x"], b["origin_y"]))
    return bloques


# ---------------------------------------------------------------------------
# Layouts por plantilla (mapeo de bloques a preguntas)
# ---------------------------------------------------------------------------

LAYOUTS: dict[str, dict] = {
    "academia20": {
        "outputColumns": ["q1..20"],
        "has_dni": False,
        "mcq_type": "QTYPE_MCQ5",
        "zones": [
            {
                "roi_pct": [0.05, 0.22, 0.95, 0.92],
                "blocks": [
                    ("MCQ_Col1_Q1_10", "q1..10"),
                    ("MCQ_Col2_Q11_20", "q11..20"),
                ],
            },
        ],
    },
    "academia50": {
        "outputColumns": ["q1..50"],
        "has_dni": False,
        "mcq_type": "QTYPE_MCQ5",
        "zones": [
            {
                "roi_pct": [0.30, 0.12, 0.88, 0.60],
                "blocks": [
                    ("MCQ_Q11_20", "q11..20"),
                    ("MCQ_Q31_40", "q31..40"),
                ],
            },
            {
                "roi_pct": [0.03, 0.60, 0.88, 0.97],
                "blocks": [
                    ("MCQ_Q1_10", "q1..10"),
                    ("MCQ_Q21_30", "q21..30"),
                    ("MCQ_Q41_50", "q41..50"),
                ],
            },
        ],
    },
    "academia100v2": {
        "outputColumns": ["q1..100", "d0..7"],
        "has_dni": True,
        "mcq_type": "QTYPE_MCQ5",
        "zones": [
            {
                "roi_pct": [0.55, 0.06, 0.97, 0.43],
                "blocks": [
                    ("MCQ_Q41_50", "q41..50"),
                    ("MCQ_Q71_80", "q71..80"),
                ],
            },
            {
                "roi_pct": [0.05, 0.43, 0.97, 0.68],
                "blocks": [
                    ("MCQ_Q1_10", "q1..10"),
                    ("MCQ_Q21_30", "q21..30"),
                    ("MCQ_Q51_60", "q51..60"),
                    ("MCQ_Q81_90", "q81..90"),
                ],
            },
            {
                "roi_pct": [0.05, 0.68, 0.97, 0.97],
                "blocks": [
                    ("MCQ_Q11_20", "q11..20"),
                    ("MCQ_Q31_40", "q31..40"),
                    ("MCQ_Q61_70", "q61..70"),
                    ("MCQ_Q91_100", "q91..100"),
                ],
            },
        ],
    },
}


# ---------------------------------------------------------------------------
# Medicion DNI (para academia100v2)
# ---------------------------------------------------------------------------

def medir_dni(gray: np.ndarray, w: int, h: int) -> dict | None:
    x1 = int(w * 0.06)
    x2 = int(w * 0.42)
    y1 = int(h * 0.06)
    y2 = int(h * 0.35)
    roi = (x1, y1, x2, y2)

    for attempt, (a_min, a_max, circ_min) in enumerate([
        (50, 3000, 0.45),
        (25, 4000, 0.35),
        (15, 5000, 0.25),
    ]):
        pts = detectar_circulos(gray, roi, area_min=a_min, area_max=a_max,
                                circularidad_min=circ_min)
        print(f"[DNI] Intento {attempt}: {len(pts)} circulos "
              f"(area=[{a_min},{a_max}], circ>={circ_min})")
        if len(pts) >= 40:
            break

    if len(pts) < 15:
        print("[DNI] No se detectaron suficientes circulos para DNI")
        return None

    pts, r_med = filtrar_por_radio(pts, 0.5)
    print(f"[DNI] Tras filtro radio (med={r_med:.1f}): {len(pts)}")

    bub_dim = max(int(round(r_med * 2 * 0.85)), 8)
    tol = r_med * 2.5

    x_cl = cluster_1d([p[0] for p in pts], tol)
    x_cl = [cl for cl in x_cl if len(cl) >= 3]
    x_cl.sort(key=lambda cl: np.mean(cl))
    col_x = [float(np.mean(cl)) for cl in x_cl]

    y_cl = cluster_1d([p[1] for p in pts], tol)
    y_cl = [cl for cl in y_cl if len(cl) >= 3]
    y_cl.sort(key=lambda cl: np.mean(cl))
    row_y = [float(np.mean(cl)) for cl in y_cl]

    print(f"[DNI] Columnas: {len(col_x)} (esperadas: 8), Filas: {len(row_y)} (esperadas: 10)")

    bubbles_gap = int(round(mediana_gap(row_y))) if len(row_y) >= 2 else 40
    labels_gap = int(round(mediana_gap(col_x))) if len(col_x) >= 2 else 40

    half = bub_dim // 2
    ox = int(round(col_x[0])) - half if col_x else int(w * 0.10)
    oy = int(round(row_y[0])) - half if row_y else int(h * 0.15)

    print(f"[DNI] bub={bub_dim} bGap={bubbles_gap} lGap={labels_gap} origin=({ox},{oy})")
    return {
        "bub_dim": bub_dim,
        "bubbles_gap": bubbles_gap,
        "labels_gap": labels_gap,
        "origin_x": ox,
        "origin_y": oy,
        "n_cols": len(col_x),
        "n_rows": len(row_y),
    }


# ---------------------------------------------------------------------------
# Generacion de template.json y config.json
# ---------------------------------------------------------------------------

def generar_template(
    nombre: str,
    w: int,
    h: int,
    zone_results: list[tuple[list[dict], list[tuple[str, str]]]],
    r_med: float,
    dni: dict | None,
    img_filename: str,
) -> dict:
    layout = LAYOUTS[nombre]
    bub_dim = max(int(round(r_med * 2 * 0.85)), 10)

    tpl: dict = {
        "pageDimensions": [w, h],
        "bubbleDimensions": [bub_dim, bub_dim],
        "outputColumns": layout["outputColumns"],
        "preProcessors": [
            {
                "name": "FeatureBasedAlignment",
                "options": {
                    "reference": img_filename,
                    "maxFeatures": 2000,
                    "goodMatchPercent": 0.2,
                    "outputWidth": w,
                    "outputHeight": h,
                },
            }
        ],
        "fieldBlocks": {},
    }

    for bloques, expected_labels in zone_results:
        n_expected = len(expected_labels)
        if len(bloques) < n_expected:
            print(f"AVISO: Zona esperaba {n_expected} bloques, detectados {len(bloques)}")
        if len(bloques) > n_expected:
            print(f"AVISO: Zona detectó {len(bloques)} bloques, usando {n_expected}")
            bloques = bloques[:n_expected]

        half = bub_dim // 2
        for i, (block_name, block_label) in enumerate(expected_labels):
            if i >= len(bloques):
                print(f"  FALTANTE: bloque {block_name} no detectado")
                continue
            b = bloques[i]
            tpl["fieldBlocks"][block_name] = {
                "fieldType": layout["mcq_type"],
                "fieldLabels": [block_label],
                "origin": [b["origin_x"] - half, b["origin_y"] - half],
                "bubblesGap": b["bubblesGap"],
                "labelsGap": b["labelsGap"],
            }

    if layout["has_dni"] and dni:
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
        "dimensions": {
            "display_width": w,
            "display_height": h,
            "processing_width": proc_w,
            "processing_height": proc_h,
        },
        "outputs": {
            "show_image_level": 0,
            "save_image_level": 0,
            "save_detections": True,
            "filter_out_multimarked_files": False,
        },
        "threshold_params": {
            "PAGE_TYPE_FOR_THRESHOLD": "white",
            "MIN_GAP": 20,
            "MIN_JUMP": 25,
            "CONFIDENT_SURPLUS": 5,
            "RELATIVE_MIN_GAP": 0.15,
        },
    }


# ---------------------------------------------------------------------------
# Deteccion MCQ por zonas
# ---------------------------------------------------------------------------

def medir_zona(
    gray: np.ndarray,
    w: int,
    h: int,
    roi_pct: list[float],
    zone_name: str,
) -> tuple[list[dict], float]:
    roi = (
        int(w * roi_pct[0]),
        int(h * roi_pct[1]),
        int(w * roi_pct[2]),
        int(h * roi_pct[3]),
    )

    area_min = max(30, int((min(w, h) / 1200) ** 2 * 80))
    area_max = int((min(w, h) / 1200) ** 2 * 3000)
    print(f"[{zone_name}] ROI={roi}, area=[{area_min},{area_max}]")

    pts = detectar_circulos(gray, roi, area_min=area_min, area_max=area_max, circularidad_min=0.50)
    print(f"[{zone_name}] Circulos brutos: {len(pts)}")

    pts, r_med = filtrar_por_radio(pts, 0.45)
    print(f"[{zone_name}] Tras filtro radio (med={r_med:.1f}): {len(pts)}")

    if len(pts) < 10:
        print(f"[{zone_name}] AVISO: Muy pocos circulos ({len(pts)})")
        return [], r_med

    bloques = agrupar_en_bloques(pts, r_med)
    print(f"[{zone_name}] Bloques: {len(bloques)}")
    for i, b in enumerate(bloques):
        print(f"  Bloque {i}: origin=({b['origin_x']},{b['origin_y']}) "
              f"bGap={b['bubblesGap']} lGap={b['labelsGap']} "
              f"opts={b['n_opts']} rows={b['n_rows']}")

    return bloques, r_med


def medir_todas_zonas(
    gray: np.ndarray,
    w: int,
    h: int,
    nombre: str,
) -> tuple[list[tuple[list[dict], list[tuple[str, str]]]], float]:
    layout = LAYOUTS[nombre]
    zone_results: list[tuple[list[dict], list[tuple[str, str]]]] = []
    all_r_med: list[float] = []

    for zi, zone_def in enumerate(layout["zones"]):
        zone_name = f"Zona{zi}"
        bloques, r_med = medir_zona(gray, w, h, zone_def["roi_pct"], zone_name)
        if r_med > 0:
            all_r_med.append(r_med)
        zone_results.append((bloques, zone_def["blocks"]))

    global_r_med = float(np.median(all_r_med)) if all_r_med else 15.0
    return zone_results, global_r_med


# ---------------------------------------------------------------------------
# Diagnostico visual
# ---------------------------------------------------------------------------

def dibujar_diagnostico(
    img: np.ndarray,
    zone_results: list[tuple[list[dict], list[tuple[str, str]]]],
    dni: dict | None,
    r_med: float,
) -> np.ndarray:
    vis = img.copy()

    for bloques, expected_labels in zone_results:
        for i, b in enumerate(bloques):
            label = expected_labels[i][0] if i < len(expected_labels) else f"Block_{i}"
            color = (0, 255, 0)
            ox, oy = b["origin_x"], b["origin_y"]
            cv2.circle(vis, (ox, oy), 6, (0, 0, 255), -1)
            cv2.putText(vis, label, (ox - 10, oy - 12),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)

            n_rows = b["n_rows"]
            n_opts = min(b["n_opts"], 5)
            for ri in range(n_rows):
                for oi in range(n_opts):
                    x = ox + oi * b["bubblesGap"]
                    y = oy + ri * b["labelsGap"]
                    cv2.circle(vis, (x, y), int(r_med), color, 1)

    if dni:
        ox, oy = dni["origin_x"], dni["origin_y"]
        cv2.circle(vis, (ox, oy), 6, (255, 0, 0), -1)
        cv2.putText(vis, "DNI", (ox - 10, oy - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 0, 0), 1)
        for ci in range(dni.get("n_cols", 8)):
            for ri in range(dni.get("n_rows", 10)):
                x = ox + ci * dni["labels_gap"]
                y = oy + ri * dni["bubbles_gap"]
                cv2.circle(vis, (x, y), int(dni["bub_dim"] / 2), (255, 0, 0), 1)

    return vis


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    if len(sys.argv) < 2:
        print("Uso: python tools/medir_plantillas_nuevas.py <carpeta_plantilla>")
        print("Ejemplo: python tools/medir_plantillas_nuevas.py plantillas/academia20")
        sys.exit(1)

    carpeta = Path(sys.argv[1])
    if not carpeta.is_absolute():
        carpeta = RAIZ / carpeta
    carpeta = carpeta.resolve()

    nombre = carpeta.name
    if nombre not in LAYOUTS:
        print(f"ERROR: Layout no definido para '{nombre}'")
        print(f"Plantillas soportadas: {', '.join(LAYOUTS.keys())}")
        sys.exit(1)

    img_candidates = list(carpeta.glob("plantilla_*.png")) + list(carpeta.glob("plantilla_*.jpg"))
    if not img_candidates:
        img_candidates = [f for f in carpeta.iterdir()
                          if f.suffix.lower() in (".png", ".jpg", ".jpeg") and f.is_file()]
    if not img_candidates:
        print(f"ERROR: No se encontro imagen en {carpeta}")
        sys.exit(1)

    img_path = img_candidates[0]
    img = cv2.imread(str(img_path))
    if img is None:
        raise SystemExit(f"No se puede leer: {img_path}")

    h, w = img.shape[:2]
    print(f"Imagen: {img_path.name}  {w}x{h}")
    print(f"Plantilla: {nombre}")
    print(f"{'=' * 60}")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    zone_results, r_med = medir_todas_zonas(gray, w, h, nombre)

    dni = None
    if LAYOUTS[nombre]["has_dni"]:
        dni = medir_dni(gray, w, h)

    template = generar_template(nombre, w, h, zone_results, r_med, dni, img_path.name)
    config = generar_config(w, h)

    out_template = carpeta / "template.json"
    out_config = carpeta / "config.json"
    out_template.write_text(json.dumps(template, indent=2), encoding="utf-8")
    out_config.write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"\nEscrito: {out_template}")
    print(f"Escrito: {out_config}")

    vis = dibujar_diagnostico(img, zone_results, dni, r_med)
    salida = carpeta / "diagnostico_medicion.png"
    cv2.imwrite(str(salida), vis)
    print(f"Diagnostico: {salida}")

    print(f"\n{'=' * 60}")
    print("RESUMEN")
    print(f"{'=' * 60}")
    print(f"pageDimensions: [{w}, {h}]")
    bub_dim = max(int(round(r_med * 2 * 0.85)), 10)
    print(f"bubbleDimensions: [{bub_dim}, {bub_dim}]")
    total_blocks = 0
    for bloques, expected_labels in zone_results:
        for i, b in enumerate(bloques):
            label = expected_labels[i][1] if i < len(expected_labels) else "?"
            print(f"  {label}: origin=({b['origin_x']},{b['origin_y']}) "
                  f"bGap={b['bubblesGap']} lGap={b['labelsGap']} rows={b['n_rows']}")
            total_blocks += 1
    print(f"Total bloques MCQ: {total_blocks}")
    if dni:
        print(f"DNI: origin=({dni['origin_x']},{dni['origin_y']}) "
              f"bGap={dni['bubbles_gap']} lGap={dni['labels_gap']} "
              f"cols={dni['n_cols']} rows={dni['n_rows']}")

    print(f"\nVerificar:")
    print(f"  .\\venv\\Scripts\\python.exe tools\\calibrar_plantilla.py {carpeta.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
