r"""Análisis preciso de coordenadas para plantilla100v1.

Usa los parámetros óptimos encontrados en el diagnóstico previo.
Deduplica puntos y extrae la estructura completa del grid MCQ y DNI.
"""
from __future__ import annotations
import json
from collections import defaultdict
from pathlib import Path
import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
IMG = RAIZ / "plantillas" / "academia100v1" / "plantilla_academia100v1.png"
OUT_DIR = RAIZ / "plantillas" / "academia100v1"


def cluster_1d(vals, tol):
    if not vals:
        return []
    vs = sorted(vals)
    cl = [[vs[0]]]
    for v in vs[1:]:
        if abs(v - np.mean(cl[-1])) < tol:
            cl[-1].append(v)
        else:
            cl.append([v])
    return cl


def dedup_circles(pts, min_dist):
    """Elimina círculos duplicados (misma posición detectada 2 veces)."""
    if not pts:
        return pts
    used = [False] * len(pts)
    result = []
    for i, p in enumerate(pts):
        if used[i]:
            continue
        group = [p]
        for j in range(i + 1, len(pts)):
            if used[j]:
                continue
            dist = np.sqrt((p[0] - pts[j][0])**2 + (p[1] - pts[j][1])**2)
            if dist < min_dist:
                group.append(pts[j])
                used[j] = True
        used[i] = True
        cx = np.mean([g[0] for g in group])
        cy = np.mean([g[1] for g in group])
        cr = np.mean([g[2] for g in group])
        result.append((cx, cy, cr))
    return result


def mediana_gap(vals):
    vs = sorted(vals)
    gaps = [vs[i+1] - vs[i] for i in range(len(vs) - 1)]
    return float(np.median(gaps)) if gaps else 0


def main():
    img = cv2.imread(str(IMG))
    if img is None:
        raise SystemExit(f"No se puede leer: {IMG}")
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    vis = img.copy()
    print(f"Imagen: {w}x{h}")

    # ===================================================================
    # MCQ: 4 columnas x 25 filas x 5 opciones
    # ===================================================================
    print(f"\n{'='*60}")
    print("MCQ ANALYSIS")
    print(f"{'='*60}")

    mcq_x1 = int(w * 0.38)
    mcq_y1 = int(h * 0.25)
    mcq_roi = gray[mcq_y1:h, mcq_x1:w]

    # Usar parámetros más permisivos para capturar MÁS círculos
    # Luego filtrar
    blur = cv2.GaussianBlur(mcq_roi, (9, 9), 2)
    all_pts = []
    for p1 in [20, 30]:
        for p2 in [12, 15, 18]:
            circles = cv2.HoughCircles(
                blur, cv2.HOUGH_GRADIENT, dp=1.0,  # dp=1.0 reduce duplicados
                minDist=20,
                param1=p1, param2=p2,
                minRadius=12, maxRadius=26,
            )
            if circles is not None:
                for c in circles[0]:
                    all_pts.append((c[0] + mcq_x1, c[1] + mcq_y1, c[2]))

    print(f"Puntos brutos (todas configs): {len(all_pts)}")

    # Dedup agresivo
    pts_mcq = dedup_circles(all_pts, min_dist=15)
    print(f"Tras dedup (dist=15): {len(pts_mcq)}")

    # Filtrar por radio cercano a la mediana
    radii = [p[2] for p in pts_mcq]
    r_med = float(np.median(radii))
    pts_mcq = [p for p in pts_mcq if abs(p[2] - r_med) < r_med * 0.5]
    print(f"Tras filtro radio (med={r_med:.1f}): {len(pts_mcq)}")

    # Cluster filas por Y (sin filtro mínimo)
    tol_y = r_med * 1.5
    row_cl = cluster_1d([p[1] for p in pts_mcq], tol_y)
    print(f"Todas las filas (sin filtro): {len(row_cl)}")
    for i, cl in enumerate(row_cl):
        row_cl_sorted = sorted(row_cl, key=lambda c: np.mean(c))
    row_cl = row_cl_sorted

    # Mostrar todas las filas con su conteo
    print("Distribución por fila:")
    for i, cl in enumerate(row_cl):
        ym = np.mean(cl)
        print(f"  Fila {i:2d}: y~{ym:7.1f}, n={len(cl):3d}")

    # Filtrar filas con suficientes puntos (>= 8 para ser una fila real)
    row_cl_good = [cl for cl in row_cl if len(cl) >= 8]
    row_y = [float(np.mean(cl)) for cl in row_cl_good]
    print(f"\nFilas con >=8 pts: {len(row_y)}")

    if len(row_y) >= 2:
        rg = [row_y[i+1] - row_y[i] for i in range(len(row_y)-1)]
        print(f"Row gaps: min={min(rg):.1f} max={max(rg):.1f} med={np.median(rg):.1f}")
        print(f"Gaps detallados: {[f'{g:.1f}' for g in rg]}")

    # Analizar columnas usando MÚLTIPLES filas para robustez
    if row_y:
        # Recoger puntos X de múltiples filas buenas
        all_row_xs = []
        for ry in row_y:
            xs = sorted([p[0] for p in pts_mcq if abs(p[1] - ry) < tol_y])
            if len(xs) >= 15:  # al menos 15 puntos (4 cols × 5 - 5 missing)
                all_row_xs.append(xs)

        print(f"\nFilas con >=15 pts para análisis X: {len(all_row_xs)}")

        # Método: buscar secuencias de 5 puntos equidistantes (~61px gap)
        # Esto filtra el ruido de números de pregunta
        expected_gap = 61.0
        gap_tol = 15.0  # tolerancia de ±15px

        def find_5_sequences(xs, expected_gap, tol):
            """Encuentra grupos de 5 puntos equidistantes en xs."""
            seqs = []
            used = set()
            for start_i in range(len(xs)):
                if start_i in used:
                    continue
                seq = [xs[start_i]]
                last_x = xs[start_i]
                used_temp = {start_i}
                for next_i in range(start_i + 1, len(xs)):
                    if next_i in used:
                        continue
                    gap = xs[next_i] - last_x
                    if abs(gap - expected_gap) < tol:
                        seq.append(xs[next_i])
                        used_temp.add(next_i)
                        last_x = xs[next_i]
                        if len(seq) == 5:
                            break
                    elif gap > expected_gap + tol:
                        break
                if len(seq) == 5:
                    seqs.append(seq)
                    used.update(used_temp)
            return seqs

        # Buscar columnas en cada fila
        col_firsts = defaultdict(list)  # col_index -> [first_x values]
        col_gaps = []

        for xs in all_row_xs:
            seqs = find_5_sequences(xs, expected_gap, gap_tol)
            if len(seqs) >= 4:
                for ci, seq in enumerate(seqs[:4]):
                    col_firsts[ci].append(seq[0])
                    for j in range(4):
                        col_gaps.append(seq[j+1] - seq[j])

        print(f"Columnas encontradas consistentemente: {len(col_firsts)}")
        subgroups = []
        for ci in range(min(4, len(col_firsts))):
            if ci in col_firsts:
                med_x = float(np.median(col_firsts[ci]))
                subgroups.append([med_x, med_x + expected_gap, med_x + 2*expected_gap,
                                  med_x + 3*expected_gap, med_x + 4*expected_gap])
                print(f"  Col {ci}: first_x~{med_x:.0f} (de {len(col_firsts[ci])} filas)")

        if col_gaps:
            mcq_option_gap_real = float(np.median(col_gaps))
            print(f"  Gap entre opciones (mediana real): {mcq_option_gap_real:.1f}")
        else:
            mcq_option_gap_real = expected_gap

        # VALIDAR inter-column gaps (deben ser uniformes)
        if len(subgroups) >= 2:
            inter_col = [subgroups[i+1][0] - subgroups[i][0] for i in range(len(subgroups)-1)]
            print(f"  Inter-column gaps: {[f'{g:.0f}' for g in inter_col]}")
            med_inter = float(np.median(inter_col))
            # Si hay inconsistencias (>10% desviación), usar Col1 y Col2 para extrapolar
            max_dev = max(abs(g - med_inter) for g in inter_col)
            if max_dev > med_inter * 0.10:
                print(f"  AVISO: Inter-column gaps inconsistentes (max_dev={max_dev:.0f})")
                if len(col_firsts[0]) >= 15 and len(col_firsts[1]) >= 15:
                    c1 = float(np.median(col_firsts[0]))
                    c2 = float(np.median(col_firsts[1]))
                    step = c2 - c1
                    print(f"  Extrapolando desde Col0={c1:.0f} y Col1={c2:.0f}, step={step:.0f}")
                    subgroups = []
                    for ci in range(4):
                        fx = c1 + ci * step
                        subgroups.append([fx + j * expected_gap for j in range(5)])
                    print(f"  Columnas extrapoladas: {[f'{sg[0]:.0f}' for sg in subgroups]}")
                    inter_col = [subgroups[i+1][0] - subgroups[i][0] for i in range(len(subgroups)-1)]
                    print(f"  Inter-column gaps corregidos: {[f'{g:.0f}' for g in inter_col]}")

    # ===================================================================
    # DNI: 8 columnas x 10 filas
    # ===================================================================
    print(f"\n{'='*60}")
    print("DNI ANALYSIS")
    print(f"{'='*60}")

    dni_x1 = int(w * 0.10)
    dni_x2 = int(w * 0.42)
    dni_y1 = int(h * 0.42)
    dni_y2 = int(h * 0.92)
    dni_roi = gray[dni_y1:dni_y2, dni_x1:dni_x2]
    blur_dni = cv2.GaussianBlur(dni_roi, (9, 9), 2)

    circles = cv2.HoughCircles(
        blur_dni, cv2.HOUGH_GRADIENT, dp=1.0,
        minDist=20,
        param1=20, param2=18,
        minRadius=12, maxRadius=24,
    )

    if circles is not None:
        pts_dni = [(c[0] + dni_x1, c[1] + dni_y1, c[2]) for c in circles[0]]
    else:
        pts_dni = []

    pts_dni = dedup_circles(pts_dni, min_dist=15)
    print(f"Puntos tras dedup: {len(pts_dni)}")

    r_med_dni = float(np.median([p[2] for p in pts_dni])) if pts_dni else 10
    pts_dni = [p for p in pts_dni if abs(p[2] - r_med_dni) < r_med_dni * 0.5]
    print(f"Tras filtro radio (med={r_med_dni:.1f}): {len(pts_dni)}")

    tol_dni = r_med_dni * 1.5
    x_cl = cluster_1d([p[0] for p in pts_dni], tol_dni)
    x_cl = [c for c in x_cl if len(c) >= 5]
    x_cl.sort(key=lambda c: np.mean(c))
    col_x = [float(np.mean(c)) for c in x_cl]

    y_cl = cluster_1d([p[1] for p in pts_dni], tol_dni)
    y_cl = [c for c in y_cl if len(c) >= 4]
    y_cl.sort(key=lambda c: np.mean(c))
    row_y_dni = [float(np.mean(c)) for c in y_cl]

    # Filtrar filas espurias por gap outlier (DNI debe tener 10 filas uniformes)
    if len(row_y_dni) > 10:
        # Encontrar la mejor subsecuencia de 10 filas con gaps uniformes
        best_score = float('inf')
        best_start = 0
        for start in range(len(row_y_dni) - 9):
            sub = row_y_dni[start:start + 10]
            gaps = [sub[i+1] - sub[i] for i in range(9)]
            med = float(np.median(gaps))
            score = sum(abs(g - med) for g in gaps)
            if score < best_score:
                best_score = score
                best_start = start
        row_y_dni = row_y_dni[best_start:best_start + 10]
        print(f"  DNI filas filtradas: mejor subsecuencia de 10 desde idx {best_start}")

    print(f"Columnas: {len(col_x)} -> {[f'{x:.0f}' for x in col_x]}")
    print(f"Filas: {len(row_y_dni)} -> {[f'{y:.0f}' for y in row_y_dni]}")

    if len(col_x) >= 2:
        cg = [col_x[i+1] - col_x[i] for i in range(len(col_x)-1)]
        print(f"Col gaps: {[f'{g:.1f}' for g in cg]}, median={np.median(cg):.1f}")
    if len(row_y_dni) >= 2:
        rg = [row_y_dni[i+1] - row_y_dni[i] for i in range(len(row_y_dni)-1)]
        print(f"Row gaps: {[f'{g:.1f}' for g in rg]}, median={np.median(rg):.1f}")

    # ===================================================================
    # CALCULAR template.json
    # ===================================================================
    print(f"\n{'='*60}")
    print("TEMPLATE CALCULADO")
    print(f"{'='*60}")

    # DNI
    bub_dim_dni = max(int(round(r_med_dni * 2 * 0.80)), 8)
    dni_bubbles_gap = int(round(mediana_gap(row_y_dni)))  # vertical gap (entre dígitos 0-9)
    dni_labels_gap = int(round(mediana_gap(col_x)))       # horizontal gap (entre columnas d0-d7)
    dni_ox = int(round(col_x[0] - bub_dim_dni / 2)) if col_x else 0
    dni_oy = int(round(row_y_dni[0] - bub_dim_dni / 2)) if row_y_dni else 0

    print(f"DNI: bub={bub_dim_dni}, bGap={dni_bubbles_gap}, lGap={dni_labels_gap}, origin=({dni_ox},{dni_oy})")

    # MCQ - Calcular basado en los subgrupos
    if row_y and len(subgroups) >= 4:
        # bubblesGap: gap entre opciones A-B-C-D-E (horizontal)
        mcq_bubbles_gap = int(round(mcq_option_gap_real))

        # labelsGap: gap vertical entre preguntas
        mcq_labels_gap = int(round(mediana_gap(row_y)))

        r_med_mcq = float(np.median([p[2] for p in pts_mcq]))
        bub_dim_mcq = max(int(round(r_med_mcq * 2 * 0.80)), 10)

        # Origins de columnas MCQ (primera burbuja de cada grupo - bub/2)
        origins_x = []
        for sg in subgroups[:4]:
            origins_x.append(int(round(sg[0] - bub_dim_mcq / 2)))

        mcq_oy = int(round(row_y[0] - bub_dim_mcq / 2))

        print(f"MCQ: bub={bub_dim_mcq}, bGap={mcq_bubbles_gap}, lGap={mcq_labels_gap}")
        print(f"MCQ: origins_x={origins_x}, oy={mcq_oy}")
    else:
        print("ERROR: No se pudo analizar MCQ correctamente")
        return

    # ===================================================================
    # GENERAR template.json
    # ===================================================================
    template = {
        "pageDimensions": [w, h],
        "bubbleDimensions": [bub_dim_mcq, bub_dim_mcq],
        "outputColumns": ["q1..100", "d0..7"],
        "preProcessors": [],
        "fieldBlocks": {},
    }

    col_names = [
        ("MCQ_Col1_Q1_25", "q1..25"),
        ("MCQ_Col2_Q26_50", "q26..50"),
        ("MCQ_Col3_Q51_75", "q51..75"),
        ("MCQ_Col4_Q76_100", "q76..100"),
    ]
    for ci, (name, labels) in enumerate(col_names):
        template["fieldBlocks"][name] = {
            "fieldType": "QTYPE_MCQ5",
            "fieldLabels": [labels],
            "origin": [origins_x[ci], mcq_oy],
            "bubblesGap": mcq_bubbles_gap,
            "labelsGap": mcq_labels_gap,
        }

    template["fieldBlocks"]["DNI_Digits"] = {
        "fieldType": "QTYPE_INT",
        "direction": "vertical",
        "fieldLabels": ["d0..7"],
        "bubbleDimensions": [bub_dim_dni, bub_dim_dni],
        "origin": [dni_ox, dni_oy],
        "bubblesGap": dni_bubbles_gap,
        "labelsGap": dni_labels_gap,
    }

    # Config
    ratio = w / h
    proc_w = 1200
    proc_h = int(round(proc_w / ratio))
    config = {
        "dimensions": {
            "display_width": w, "display_height": h,
            "processing_width": proc_w, "processing_height": proc_h,
        },
        "outputs": {
            "show_image_level": 4, "save_image_level": 0,
            "save_detections": True, "filter_out_multimarked_files": False,
        },
        "threshold_params": {"PAGE_TYPE_FOR_THRESHOLD": "white"},
    }

    print(f"\n--- template.json ---")
    print(json.dumps(template, indent=2))

    print(f"\n--- config.json ---")
    print(json.dumps(config, indent=2))

    # Guardar
    out_tpl = OUT_DIR / "template.json"
    out_cfg = OUT_DIR / "config.json"
    out_tpl.write_text(json.dumps(template, indent=2), encoding="utf-8")
    out_cfg.write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"\nGuardado: {out_tpl}")
    print(f"Guardado: {out_cfg}")

    # Imagen de diagnóstico
    for p in pts_mcq:
        cv2.circle(vis, (int(p[0]), int(p[1])), int(p[2]), (0, 255, 0), 1)
    for p in pts_dni:
        cv2.circle(vis, (int(p[0]), int(p[1])), int(p[2]), (255, 0, 0), 1)

    out_diag = OUT_DIR / "diagnostico_medicion.png"
    cv2.imwrite(str(out_diag), vis)
    print(f"Diagnóstico: {out_diag}")
    print(f"\nVerificar: .\\venv\\Scripts\\python.exe tools\\calibrar_plantilla.py plantillas\\academia100v1")


if __name__ == "__main__":
    main()
