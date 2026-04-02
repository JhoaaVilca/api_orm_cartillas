r"""Diagnóstico exhaustivo para encontrar las burbujas de plantilla_academia100v1.png.

Prueba múltiples métodos y parámetros de detección para encontrar los círculos.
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


def main():
    img = cv2.imread(str(IMG))
    if img is None:
        raise SystemExit(f"No se puede leer: {IMG}")
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    print(f"Imagen: {w}x{h}")

    # ---------------------------------------------------------------
    # 1. Analizar histograma y contraste de la zona MCQ
    # ---------------------------------------------------------------
    mcq_x1 = int(w * 0.38)
    mcq_y1 = int(h * 0.25)
    mcq_roi = gray[mcq_y1:h, mcq_x1:w]
    print(f"\n--- Zona MCQ: x>[{mcq_x1}], y>[{mcq_y1}] ---")
    print(f"  Min={mcq_roi.min()} Max={mcq_roi.max()} Mean={mcq_roi.mean():.1f} Std={mcq_roi.std():.1f}")

    # ---------------------------------------------------------------
    # 2. Probar HoughCircles con diferentes parámetros
    # ---------------------------------------------------------------
    print("\n--- Barrido HoughCircles en zona MCQ ---")
    blur_mcq = cv2.GaussianBlur(mcq_roi, (9, 9), 2)

    best = (0, None, None)
    for p1 in [20, 30, 40, 50, 60]:
        for p2 in [12, 15, 18, 20, 25]:
            for rmin in [8, 10, 12, 14, 16]:
                rmax = rmin + 10
                circles = cv2.HoughCircles(
                    blur_mcq, cv2.HOUGH_GRADIENT, dp=1.2,
                    minDist=rmin * 2,
                    param1=p1, param2=p2,
                    minRadius=rmin, maxRadius=rmax,
                )
                n = 0 if circles is None else len(circles[0])
                # Queremos ~500 (100 preguntas x 5 opciones)
                score = -abs(n - 500)
                if n >= 100 and (best[1] is None or score > best[0]):
                    best = (score, (p1, p2, rmin, rmax), circles)
                    if 480 <= n <= 520:
                        print(f"  ** p1={p1} p2={p2} rmin={rmin} rmax={rmax}: {n} circles **")

    if best[1] is not None:
        params = best[1]
        circles = best[2][0]
        print(f"\n  Mejor: p1={params[0]} p2={params[1]} rmin={params[2]} rmax={params[3]}: {len(circles)} circles")
        radii = circles[:, 2]
        print(f"  Radio: min={radii.min():.1f} max={radii.max():.1f} mean={radii.mean():.1f} med={np.median(radii):.1f}")

        # Convertir a coords absolutas
        pts_mcq = [(c[0] + mcq_x1, c[1] + mcq_y1, c[2]) for c in circles]
    else:
        print("  No se encontraron círculos con HoughCircles")
        pts_mcq = []

    # ---------------------------------------------------------------
    # 3. Analizar estructura de los puntos MCQ
    # ---------------------------------------------------------------
    if pts_mcq:
        print(f"\n--- Análisis estructura MCQ ({len(pts_mcq)} puntos) ---")
        r_med = float(np.median([p[2] for p in pts_mcq]))
        r_tol = r_med * 0.4
        pts_mcq = [p for p in pts_mcq if abs(p[2] - r_med) < r_tol]
        print(f"  Tras filtro radio (med={r_med:.1f}, tol={r_tol:.1f}): {len(pts_mcq)}")

        # Cluster filas por Y
        tol_y = r_med * 2.5
        row_cl = cluster_1d([p[1] for p in pts_mcq], tol_y)
        row_cl = [c for c in row_cl if len(c) >= 10]
        row_cl.sort(key=lambda c: np.mean(c))
        row_y = [float(np.mean(c)) for c in row_cl]
        print(f"  Filas con >=10 pts: {len(row_y)}")

        if len(row_y) >= 2:
            row_gaps = [row_y[i+1] - row_y[i] for i in range(len(row_y)-1)]
            print(f"  Gap entre filas: min={min(row_gaps):.1f} max={max(row_gaps):.1f} med={np.median(row_gaps):.1f}")

        # Analizar primera fila detalladamente
        if row_y:
            for ri, ry in enumerate(row_y[:3]):
                row_pts = sorted([p[0] for p in pts_mcq if abs(p[1] - ry) < tol_y])
                print(f"  Fila {ri} (y~{ry:.0f}): {len(row_pts)} pts, x={[f'{x:.0f}' for x in row_pts[:25]]}")

                if len(row_pts) >= 5:
                    gaps_x = [row_pts[i+1] - row_pts[i] for i in range(len(row_pts)-1)]
                    print(f"    Gaps X: {[f'{g:.1f}' for g in gaps_x[:24]]}")

    # ---------------------------------------------------------------
    # 4. Zona DNI - HoughCircles
    # ---------------------------------------------------------------
    print(f"\n--- Zona DNI ---")
    dni_x1 = int(w * 0.10)
    dni_x2 = int(w * 0.42)
    dni_y1 = int(h * 0.42)
    dni_y2 = int(h * 0.92)
    dni_roi = gray[dni_y1:dni_y2, dni_x1:dni_x2]
    print(f"  ROI: ({dni_x1},{dni_y1}) -> ({dni_x2},{dni_y2}), size={dni_roi.shape[1]}x{dni_roi.shape[0]}")
    print(f"  Min={dni_roi.min()} Max={dni_roi.max()} Mean={dni_roi.mean():.1f}")

    blur_dni = cv2.GaussianBlur(dni_roi, (9, 9), 2)

    best_dni = (0, None, None)
    for p1 in [20, 30, 40, 50]:
        for p2 in [10, 12, 15, 18, 20]:
            for rmin in [6, 8, 10, 12, 14]:
                rmax = rmin + 8
                circles = cv2.HoughCircles(
                    blur_dni, cv2.HOUGH_GRADIENT, dp=1.2,
                    minDist=rmin * 2,
                    param1=p1, param2=p2,
                    minRadius=rmin, maxRadius=rmax,
                )
                n = 0 if circles is None else len(circles[0])
                # Esperamos 80 (8 cols x 10 filas)
                score = -abs(n - 80)
                if n >= 30 and (best_dni[1] is None or score > best_dni[0]):
                    best_dni = (score, (p1, p2, rmin, rmax), circles)

    if best_dni[1] is not None:
        params = best_dni[1]
        circles = best_dni[2][0]
        print(f"  Mejor: p1={params[0]} p2={params[1]} rmin={params[2]} rmax={params[3]}: {len(circles)} circles")
        radii = circles[:, 2]
        print(f"  Radio: min={radii.min():.1f} max={radii.max():.1f} mean={radii.mean():.1f}")

        pts_dni = [(c[0] + dni_x1, c[1] + dni_y1, c[2]) for c in circles]

        r_med = float(np.median([p[2] for p in pts_dni]))
        r_tol = r_med * 0.4
        pts_dni = [p for p in pts_dni if abs(p[2] - r_med) < r_tol]
        print(f"  Tras filtro radio: {len(pts_dni)}")

        tol = r_med * 2.0
        # Cols
        x_cl = cluster_1d([p[0] for p in pts_dni], tol)
        x_cl = [c for c in x_cl if len(c) >= 5]
        x_cl.sort(key=lambda c: np.mean(c))
        col_x = [float(np.mean(c)) for c in x_cl]
        print(f"  Columnas con >=5 pts: {len(col_x)}")
        if col_x:
            print(f"  Col X: {[f'{x:.0f}' for x in col_x]}")
            if len(col_x) >= 2:
                col_gaps = [col_x[i+1] - col_x[i] for i in range(len(col_x)-1)]
                print(f"  Col gaps: {[f'{g:.1f}' for g in col_gaps]}")

        y_cl = cluster_1d([p[1] for p in pts_dni], tol)
        y_cl = [c for c in y_cl if len(c) >= 4]
        y_cl.sort(key=lambda c: np.mean(c))
        row_y = [float(np.mean(c)) for c in y_cl]
        print(f"  Filas con >=4 pts: {len(row_y)}")
        if row_y:
            print(f"  Row Y: {[f'{y:.0f}' for y in row_y]}")
            if len(row_y) >= 2:
                row_gaps = [row_y[i+1] - row_y[i] for i in range(len(row_y)-1)]
                print(f"  Row gaps: {[f'{g:.1f}' for g in row_gaps]}")
    else:
        print("  No se encontraron círculos DNI")
        pts_dni = []

    # ---------------------------------------------------------------
    # 5. Generar imagen de diagnóstico
    # ---------------------------------------------------------------
    vis = img.copy()
    for p in pts_mcq:
        cv2.circle(vis, (int(p[0]), int(p[1])), int(p[2]), (0, 255, 0), 1)
    for p in pts_dni:
        cv2.circle(vis, (int(p[0]), int(p[1])), int(p[2]), (255, 0, 0), 1)
    
    # Dibujar ROIs
    cv2.rectangle(vis, (mcq_x1, mcq_y1), (w, h), (0, 200, 200), 2)
    cv2.rectangle(vis, (dni_x1, dni_y1), (dni_x2, dni_y2), (200, 200, 0), 2)

    out = OUT_DIR / "diagnostico_hough.png"
    cv2.imwrite(str(out), vis)
    print(f"\nDiagnóstico guardado: {out}")


if __name__ == "__main__":
    main()
