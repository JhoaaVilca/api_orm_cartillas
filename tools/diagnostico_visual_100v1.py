r"""Diagnóstico visual de alineación y detección para academia100v1.

Para cada imagen de prueba:
1. Aplica FeatureBasedAlignment (homografía)
2. Dibuja los rectángulos de cada burbuja del template sobre la imagen alineada
3. Muestra intensidad media de cada burbuja y el threshold calculado
4. Genera imagen PNG de diagnóstico con overlay de burbujas

Uso:
    .\venv\Scripts\python.exe tools\diagnostico_visual_100v1.py
    .\venv\Scripts\python.exe tools\diagnostico_visual_100v1.py tests\solo-pruebas\100v1\test2.jpeg
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from src.constants.common import TEMPLATE_FILENAME
from src.defaults import CONFIG_DEFAULTS
from src.template import Template
from src.utils.parsing import open_config_with_defaults

CARPETA_PRUEBAS = RAIZ / "tests" / "solo-pruebas" / "100v1"
PLANTILLA = RAIZ / "plantillas" / "academia100v1"
SALIDA = RAIZ / "uploads" / "debug" / "100v1_diag"


def diagnosticar_imagen(ruta_img: Path, idx: int) -> dict:
    """Procesa una imagen y genera diagnóstico visual."""
    print(f"\n{'='*70}")
    print(f"[{idx}] {ruta_img.name}")
    print(f"{'='*70}")

    img_orig = cv2.imread(str(ruta_img), cv2.IMREAD_GRAYSCALE)
    if img_orig is None:
        print("  ERROR: No se pudo leer la imagen")
        return {"archivo": ruta_img.name, "ok": False}

    h_orig, w_orig = img_orig.shape[:2]
    print(f"  Original: {w_orig}x{h_orig}")

    # Cargar config y template
    cfg_path = PLANTILLA / "config.json"
    tuning_config = open_config_with_defaults(cfg_path)
    tuning_config.outputs.show_image_level = 0
    tuning_config.outputs.save_image_level = 0

    template = Template(PLANTILLA / TEMPLATE_FILENAME, tuning_config)

    # Aplicar preprocesadores (FeatureBasedAlignment)
    from src.utils.image import ImageUtils
    img_proc = ImageUtils.resize_util(
        img_orig,
        tuning_config.dimensions.processing_width,
        tuning_config.dimensions.processing_height,
    )
    print(f"  Processing size: {img_proc.shape[1]}x{img_proc.shape[0]}")

    for pre_processor in template.pre_processors:
        img_aligned = pre_processor.apply_filter(img_proc, str(ruta_img))

    if img_aligned is None:
        print("  ERROR: Falló la alineación")
        return {"archivo": ruta_img.name, "ok": False}

    h_al, w_al = img_aligned.shape[:2]
    print(f"  Aligned: {w_al}x{h_al}")

    # Redimensionar a pageDimensions para que las coords del template coincidan
    page_w, page_h = template.page_dimensions
    img_final = ImageUtils.resize_util(img_aligned, page_w, page_h)
    print(f"  Page dims: {page_w}x{page_h}")

    # Normalizar
    if img_final.max() > img_final.min():
        img_final = ImageUtils.normalize_util(img_final)

    # Convertir a color para dibujar
    vis = cv2.cvtColor(img_final, cv2.COLOR_GRAY2BGR)

    # Recopilar todas las intensidades de burbujas
    all_intensities = []
    bubble_data = []  # (field_label, field_value, x, y, box_w, box_h, intensity)

    for field_block in template.field_blocks:
        box_w, box_h = field_block.bubble_dimensions
        for field_block_bubbles in field_block.traverse_bubbles:
            for pt in field_block_bubbles:
                x, y = pt.x, pt.y
                rect = img_final[y:y + box_h, x:x + box_w]
                if rect.size == 0:
                    intensity = 255.0
                else:
                    intensity = float(cv2.mean(rect)[0])
                all_intensities.append(intensity)
                bubble_data.append({
                    "block": field_block.name,
                    "label": pt.field_label,
                    "value": pt.field_value,
                    "x": x, "y": y,
                    "box_w": box_w, "box_h": box_h,
                    "intensity": intensity,
                })

    # Calcular estadísticas
    intensities_arr = np.array(all_intensities)
    print(f"\n  -- Estadísticas de intensidad de burbujas --")
    print(f"  Total burbujas: {len(all_intensities)}")
    print(f"  Min: {intensities_arr.min():.1f}  Max: {intensities_arr.max():.1f}")
    print(f"  Mean: {intensities_arr.mean():.1f}  Std: {intensities_arr.std():.1f}")
    print(f"  Median: {np.median(intensities_arr):.1f}")

    # Histograma simple
    hist_bins = [0, 50, 80, 100, 120, 140, 160, 180, 200, 225, 256]
    hist, _ = np.histogram(intensities_arr, bins=hist_bins)
    print(f"\n  -- Histograma de intensidades --")
    for i in range(len(hist)):
        bar = "#" * (hist[i] // 5)
        print(f"  [{hist_bins[i]:>3}-{hist_bins[i+1]:>3}): {hist[i]:>4}  {bar}")

    # Separar por bloques para analizar MCQ vs DNI
    mcq_intensities = [b["intensity"] for b in bubble_data if b["block"].startswith("MCQ")]
    dni_intensities = [b["intensity"] for b in bubble_data if b["block"].startswith("DNI")]

    if mcq_intensities:
        mcq = np.array(mcq_intensities)
        print(f"\n  -- MCQ ({len(mcq)} burbujas) --")
        print(f"  Min: {mcq.min():.1f}  Max: {mcq.max():.1f}  Mean: {mcq.mean():.1f}  Std: {mcq.std():.1f}")

    if dni_intensities:
        dni = np.array(dni_intensities)
        print(f"\n  -- DNI ({len(dni)} burbujas) --")
        print(f"  Min: {dni.min():.1f}  Max: {dni.max():.1f}  Mean: {dni.mean():.1f}  Std: {dni.std():.1f}")

    # Dibujar burbujas sobre la imagen
    # Color: verde (marcada, <threshold estimado) / rojo (no marcada)
    # Threshold estimado: media - 0.6 * std (heurístico para separar marcas)
    estimated_thr = np.median(intensities_arr) * 0.75
    print(f"\n  Threshold estimado (median*0.75): {estimated_thr:.1f}")

    n_marked = 0
    n_empty = 0
    for b in bubble_data:
        x, y, bw, bh = b["x"], b["y"], b["box_w"], b["box_h"]
        intensity = b["intensity"]

        if intensity < estimated_thr:
            color = (0, 200, 0)  # Verde: marcada
            n_marked += 1
        else:
            color = (0, 0, 200)  # Rojo: vacía
            n_empty += 1

        # Dibujar rectángulo de la burbuja
        cv2.rectangle(vis, (x, y), (x + bw, y + bh), color, 1)

        # Escribir intensidad en texto pequeño
        cv2.putText(vis, f"{int(intensity)}", (x + 1, y + bh - 2),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.28, color, 1)

    print(f"  Marcadas (< thr): {n_marked}  |  Vacías: {n_empty}")

    # Analizar por pregunta (MCQ): detectar una marcada por fila
    print(f"\n  -- Detección por pregunta (primeras 10 MCQ) --")
    # Agrupar por field_label
    from collections import defaultdict
    labels_map = defaultdict(list)
    for b in bubble_data:
        if b["block"].startswith("MCQ"):
            labels_map[b["label"]].append(b)

    detected_answers = {}
    for label in sorted(labels_map.keys(), key=lambda k: int(k[1:]) if k[1:].isdigit() else 0)[:10]:
        bubbles = labels_map[label]
        sorted_b = sorted(bubbles, key=lambda b: b["intensity"])
        best = sorted_b[0]
        second = sorted_b[1] if len(sorted_b) > 1 else None
        gap = (second["intensity"] - best["intensity"]) if second else 0

        vals_str = "  ".join(f"{b['value']}:{b['intensity']:.0f}" for b in sorted_b)
        det = best["value"] if gap >= 30 else "?"
        detected_answers[label] = det
        marker = "<<" if gap >= 30 else "  (gap insuficiente)"
        print(f"  {label:>4}: {vals_str}  -> {det} (gap={gap:.0f}) {marker}")

    # DNI
    print(f"\n  -- Detección DNI --")
    dni_map = defaultdict(list)
    for b in bubble_data:
        if b["block"].startswith("DNI"):
            dni_map[b["label"]].append(b)

    dni_result = []
    for label in sorted(dni_map.keys(), key=lambda k: int(k[1:]) if k[1:].isdigit() else 0):
        bubbles = dni_map[label]
        sorted_b = sorted(bubbles, key=lambda b: b["intensity"])
        best = sorted_b[0]
        second = sorted_b[1] if len(sorted_b) > 1 else None
        gap = (second["intensity"] - best["intensity"]) if second else 0
        det = best["value"] if gap >= 25 else "?"
        dni_result.append(det)
        print(f"  {label}: best={best['value']}({best['intensity']:.0f}) gap={gap:.0f} -> {det}")

    print(f"  DNI detectado: {''.join(dni_result)}")

    # Guardar imagen de diagnóstico
    out_path = SALIDA / f"diag_{ruta_img.stem}.png"
    cv2.imwrite(str(out_path), vis)
    print(f"\n  Imagen diagnóstico: {out_path}")

    return {
        "archivo": ruta_img.name,
        "ok": True,
        "n_marked": n_marked,
        "n_empty": n_empty,
        "intensidad_min": float(intensities_arr.min()),
        "intensidad_max": float(intensities_arr.max()),
        "intensidad_mean": float(intensities_arr.mean()),
        "threshold_est": float(estimated_thr),
    }


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)

    if len(sys.argv) > 1:
        rutas = [Path(a) for a in sys.argv[1:] if not a.startswith("--")]
    else:
        rutas = sorted(
            f for f in CARPETA_PRUEBAS.iterdir()
            if f.suffix.lower() in (".png", ".jpg", ".jpeg")
        )

    if not rutas:
        print(f"No se encontraron imágenes en {CARPETA_PRUEBAS}")
        return

    print(f"Plantilla: {PLANTILLA}")
    print(f"Imágenes:  {len(rutas)}")

    resultados = []
    for i, ruta in enumerate(rutas, 1):
        res = diagnosticar_imagen(ruta, i)
        resultados.append(res)

    # Resumen
    print(f"\n{'='*70}")
    print("RESUMEN DIAGNÓSTICO")
    print(f"{'='*70}")
    print(f"{'Archivo':<15} {'OK':>3} {'Marcadas':>8} {'Vacías':>7} {'Min':>6} {'Max':>6} {'Mean':>6} {'THR':>6}")
    for r in resultados:
        if r["ok"]:
            print(f"{r['archivo']:<15} {'✓':>3} {r['n_marked']:>8} {r['n_empty']:>7} "
                  f"{r['intensidad_min']:>6.1f} {r['intensidad_max']:>6.1f} "
                  f"{r['intensidad_mean']:>6.1f} {r['threshold_est']:>6.1f}")
        else:
            print(f"{r['archivo']:<15} {'✗':>3}")

    # Guardar JSON
    out_json = SALIDA / "diagnostico.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(resultados, f, indent=2, ensure_ascii=False)
    print(f"\nResultados: {out_json}")


if __name__ == "__main__":
    main()
