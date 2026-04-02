"""Diagnóstico de la calidad de alineación FeatureBasedAlignment para academia100v1.

Muestra para cada imagen de test:
- Número de keypoints ORB en la imagen fuente
- Número de matches con la referencia
- Calidad de los top matches
- Estadísticas del resultado alineado (media, std, histograma)
"""
from __future__ import annotations
import sys
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
CARPETA_PRUEBAS = RAIZ / "tests" / "solo-pruebas" / "100v1"
PLANTILLA = RAIZ / "plantillas" / "academia100v1"
REF_IMG_PATH = PLANTILLA / "plantilla_academia100v1.png"

PROC_W, PROC_H = 1200, 1000
OUT_W, OUT_H = 2804, 2336
MAX_FEATURES = 2000
GOOD_MATCH_PERCENT = 0.2


def diagnosticar(img_path: Path):
    """Diagnóstico de alineación para una imagen."""
    print(f"\n{'='*70}")
    print(f"  {img_path.name}")
    print(f"{'='*70}")

    # Leer imágenes
    src_orig = cv2.imread(str(img_path), cv2.IMREAD_GRAYSCALE)
    ref_orig = cv2.imread(str(REF_IMG_PATH), cv2.IMREAD_GRAYSCALE)

    if src_orig is None:
        print("  ERROR: No se pudo leer la imagen")
        return
    if ref_orig is None:
        print("  ERROR: No se pudo leer la referencia")
        return

    h_src, w_src = src_orig.shape
    print(f"  Original: {w_src}x{h_src}")

    # Resize a processing
    src = cv2.resize(src_orig, (PROC_W, PROC_H))
    ref = cv2.resize(ref_orig, (PROC_W, PROC_H))

    # Normalizar
    src_norm = cv2.normalize(src, None, 0, 255, cv2.NORM_MINMAX)

    # ORB
    orb = cv2.ORB_create(MAX_FEATURES)
    kp_src, desc_src = orb.detectAndCompute(src_norm, None)
    kp_ref, desc_ref = orb.detectAndCompute(ref, None)
    print(f"  Keypoints: fuente={len(kp_src)}, referencia={len(kp_ref)}")

    if desc_src is None or desc_ref is None:
        print("  ERROR: No se pudieron extraer descriptores")
        return

    # Matching
    matcher = cv2.DescriptorMatcher_create(cv2.DESCRIPTOR_MATCHER_BRUTEFORCE_HAMMING)
    matches = list(matcher.match(desc_src, desc_ref, None))
    matches.sort(key=lambda x: x.distance)
    print(f"  Total matches: {len(matches)}")

    # Top matches
    n_good = int(len(matches) * GOOD_MATCH_PERCENT)
    good_matches = matches[:n_good]
    print(f"  Good matches ({GOOD_MATCH_PERCENT*100:.0f}%): {n_good}")

    if good_matches:
        dists = [m.distance for m in good_matches]
        print(f"  Distancias matches: min={min(dists):.0f} max={max(dists):.0f} "
              f"media={np.mean(dists):.1f} std={np.std(dists):.1f}")

    # Homography
    if len(good_matches) < 4:
        print("  ERROR: Insuficientes matches para homografía")
        return

    pts_src = np.array([kp_src[m.queryIdx].pt for m in good_matches], dtype=np.float32)
    pts_ref = np.array([kp_ref[m.trainIdx].pt for m in good_matches], dtype=np.float32)

    h_mat, mask = cv2.findHomography(pts_src, pts_ref, cv2.RANSAC)
    if mask is not None:
        inliers = int(mask.sum())
        print(f"  RANSAC inliers: {inliers}/{len(good_matches)} ({100*inliers/len(good_matches):.1f}%)")
    else:
        print("  ERROR: findHomography falló")
        return

    # Warped result (processing resolution)
    warped = cv2.warpPerspective(src_norm, h_mat, (PROC_W, PROC_H))

    # Estadísticas del resultado
    print(f"\n  Imagen alineada (proc):")
    print(f"    Media:  {np.mean(warped):.1f}  Std: {np.std(warped):.1f}")
    print(f"    Min:    {warped.min()}  Max: {warped.max()}")

    # Referencia stats
    print(f"  Imagen referencia (proc):")
    print(f"    Media:  {np.mean(ref):.1f}  Std: {np.std(ref):.1f}")

    # Diferencia
    diff = cv2.absdiff(warped, ref)
    print(f"  Diferencia (alineada vs ref):")
    print(f"    Media: {np.mean(diff):.1f}  Max: {diff.max()}")

    # Guardar diagnóstico visual
    out_dir = RAIZ / "uploads" / "debug" / "100v1_diag"
    out_dir.mkdir(parents=True, exist_ok=True)

    stem = img_path.stem
    # Guardar alineada
    cv2.imwrite(str(out_dir / f"{stem}_aligned.png"), warped)

    # Guardar con matches dibujados
    matches_img = cv2.drawMatches(src_norm, kp_src, ref, kp_ref,
                                   good_matches[:30], None,
                                   flags=cv2.DrawMatchesFlags_NOT_DRAW_SINGLE_POINTS)
    cv2.imwrite(str(out_dir / f"{stem}_matches.png"), matches_img)

    # Hi-res warped (como lo hace la producción)
    sx, sy = OUT_W / PROC_W, OUT_H / PROC_H
    S = np.array([[sx, 0, 0], [0, sy, 0], [0, 0, 1]], dtype=np.float64)
    S_inv = np.array([[1/sx, 0, 0], [0, 1/sy, 0], [0, 0, 1]], dtype=np.float64)
    h_scaled = S @ h_mat @ S_inv

    src_hires = cv2.resize(src_orig, (OUT_W, OUT_H))
    warped_hires = cv2.warpPerspective(src_hires, h_scaled, (OUT_W, OUT_H))

    print(f"\n  Imagen alineada (hi-res {OUT_W}x{OUT_H}):")
    print(f"    Media:  {np.mean(warped_hires):.1f}  Std: {np.std(warped_hires):.1f}")

    cv2.imwrite(str(out_dir / f"{stem}_aligned_hires.png"), warped_hires)

    # Test con niveles
    # Simular Levels: low=0.05, high=0.85, gamma=0.8
    low, high, gamma = 13, 217, 0.8
    lut = np.zeros(256, dtype=np.uint8)
    for i in range(256):
        if i <= low:
            lut[i] = 0
        elif i >= high:
            lut[i] = 255
        else:
            lut[i] = int(((i - low) / (high - low)) ** (1.0/gamma) * 255)
    leveled = cv2.LUT(warped_hires, lut)
    print(f"  Con Levels (low=0.05, high=0.85, gamma=0.8):")
    print(f"    Media:  {np.mean(leveled):.1f}  Std: {np.std(leveled):.1f}")
    cv2.imwrite(str(out_dir / f"{stem}_leveled.png"), leveled)

    return True


def main():
    if len(sys.argv) > 1:
        rutas = [Path(a) for a in sys.argv[1:]]
    else:
        rutas = sorted(
            f for f in CARPETA_PRUEBAS.iterdir()
            if f.suffix.lower() in (".png", ".jpg", ".jpeg")
        )

    print(f"Referencia: {REF_IMG_PATH}")
    print(f"Parámetros: maxFeatures={MAX_FEATURES}, goodMatchPercent={GOOD_MATCH_PERCENT}")
    print(f"Procesamiento: {PROC_W}x{PROC_H}, Salida: {OUT_W}x{OUT_H}")

    for ruta in rutas:
        diagnosticar(ruta)


if __name__ == "__main__":
    main()
