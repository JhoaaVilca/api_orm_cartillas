r"""Verifica numéricamente la alineación del template con los círculos detectados."""
import json
from pathlib import Path
import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
CARPETA = RAIZ / "plantillas" / "academia100v1"
IMG = CARPETA / "plantilla_academia100v1.png"
TPL = CARPETA / "template.json"

def main():
    tpl = json.loads(TPL.read_text("utf-8"))
    img = cv2.imread(str(IMG))
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    print(f"Imagen: {w}x{h}")

    page_w, page_h = tpl["pageDimensions"]
    bub_w, bub_h = tpl["bubbleDimensions"]

    # Detectar círculos reales
    blur = cv2.GaussianBlur(gray, (9, 9), 2)

    # MCQ zone
    mcq_x1 = int(w * 0.38)
    mcq_y1 = int(h * 0.25)
    mcq_roi = blur[mcq_y1:h, mcq_x1:w]
    circles = cv2.HoughCircles(mcq_roi, cv2.HOUGH_GRADIENT, dp=1.0,
                                minDist=20, param1=20, param2=15,
                                minRadius=12, maxRadius=26)
    if circles is not None:
        mcq_pts = [(c[0] + mcq_x1, c[1] + mcq_y1) for c in circles[0]]
    else:
        mcq_pts = []

    # DNI zone
    dni_x1, dni_y1 = int(w * 0.10), int(h * 0.42)
    dni_x2, dni_y2 = int(w * 0.42), int(h * 0.92)
    dni_roi = blur[dni_y1:dni_y2, dni_x1:dni_x2]
    circles = cv2.HoughCircles(dni_roi, cv2.HOUGH_GRADIENT, dp=1.0,
                                minDist=20, param1=20, param2=18,
                                minRadius=12, maxRadius=24)
    if circles is not None:
        dni_pts = [(c[0] + dni_x1, c[1] + dni_y1) for c in circles[0]]
    else:
        dni_pts = []

    print(f"Círculos detectados: MCQ={len(mcq_pts)}, DNI={len(dni_pts)}")

    # Verificar cada bloque
    FIELD_TYPES = {
        "QTYPE_MCQ5": ["A", "B", "C", "D", "E"],
    }
    DIRECTIONS = {
        "QTYPE_INT": "vertical",
        "QTYPE_MCQ5": "horizontal",
    }

    # Fase 1: Evaluar alineación actual
    print("\n=== ALINEACIÓN ACTUAL ===")
    for block_name, block in tpl["fieldBlocks"].items():
        _eval_block(block_name, block, bub_w, bub_h, FIELD_TYPES, DIRECTIONS, mcq_pts, dni_pts)

    # Fase 2: Optimizar origins de MCQ (buscar offset óptimo en X e Y)
    print("\n=== OPTIMIZACIÓN DE ORIGINS MCQ ===")
    best_origins = {}
    for block_name, block in tpl["fieldBlocks"].items():
        if "DNI" in block_name:
            continue
        ox, oy = block["origin"]
        bg = block["bubblesGap"]
        lg = block["labelsGap"]
        bb = [bub_w, bub_h]
        n_labels = _count_labels(block)
        n_opts = 5

        best_err = float('inf')
        best_dx = 0
        for dx in range(-30, 31):
            errs = []
            for qi in range(n_labels):
                for oi in range(n_opts):
                    cx = (ox + dx) + oi * bg + bb[0] / 2
                    cy = oy + qi * lg + bb[1] / 2
                    dists = [np.sqrt((cx - px)**2 + (cy - py)**2) for px, py in mcq_pts]
                    errs.append(min(dists))
            med = float(np.median(errs))
            if med < best_err:
                best_err = med
                best_dx = dx

        new_ox = ox + best_dx
        print(f"  {block_name}: origin_x {ox} -> {new_ox} (dx={best_dx:+d}, error {best_err:.1f})")
        best_origins[block_name] = new_ox

    # Fase 3: Aplicar optimización y re-evaluar
    print("\n=== ALINEACIÓN OPTIMIZADA ===")
    for block_name, block in tpl["fieldBlocks"].items():
        if block_name in best_origins:
            block["origin"][0] = best_origins[block_name]
        _eval_block(block_name, block, bub_w, bub_h, FIELD_TYPES, DIRECTIONS, mcq_pts, dni_pts)

    # Guardar template optimizado
    TPL.write_text(json.dumps(tpl, indent=2), encoding="utf-8")
    print(f"\nTemplate optimizado guardado: {TPL}")


def _count_labels(block):
    labels = block["fieldLabels"][0]
    if ".." in labels:
        parts = labels.split("..")
        for i, c in enumerate(parts[0]):
            if c.isdigit():
                parts[0] = parts[0][i:]
                break
        return int(parts[1]) - int(parts[0]) + 1
    return 1


def _eval_block(block_name, block, bub_w, bub_h, FIELD_TYPES, DIRECTIONS, mcq_pts, dni_pts):
    ox, oy = block["origin"]
    bg = block["bubblesGap"]
    lg = block["labelsGap"]
    ft = block["fieldType"]
    direction = DIRECTIONS.get(ft, "horizontal")
    bb = block.get("bubbleDimensions", [bub_w, bub_h])

    n_labels = _count_labels(block)
    n_opts = len(FIELD_TYPES.get(ft, list(range(10))))
    pts = dni_pts if "DNI" in block_name else mcq_pts

    errors = []
    matched = 0
    total = 0
    for qi in range(n_labels):
        for oi in range(n_opts):
            if direction == "vertical":
                cx = ox + qi * lg + bb[0] / 2
                cy = oy + oi * bg + bb[1] / 2
            else:
                cx = ox + oi * bg + bb[0] / 2
                cy = oy + qi * lg + bb[1] / 2
            total += 1
            if pts:
                dists = [np.sqrt((cx - px)**2 + (cy - py)**2) for px, py in pts]
                min_d = min(dists)
                errors.append(min_d)
                if min_d < bb[0] * 0.8:
                    matched += 1

    if errors:
        arr = np.array(errors)
        pct = matched / total * 100
        print(f"  {block_name}: {matched}/{total} ({pct:.0f}%) "
              f"err: med={np.median(arr):.1f} mean={arr.mean():.1f} max={arr.max():.1f} p95={np.percentile(arr, 95):.1f}")


if __name__ == "__main__":
    main()
