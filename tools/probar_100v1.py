r"""Prueba offline de la plantilla academia100v1 contra imágenes de tests/solo-pruebas/100v1.

Ejecuta la detección OMR directamente (sin API) para cada imagen y genera
un reporte + imágenes de diagnóstico.

Uso:
    .\venv\Scripts\python.exe tools\probar_100v1.py
    .\venv\Scripts\python.exe tools\probar_100v1.py tests\solo-pruebas\100v1\test1.png
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from src.single_image import detect_answers_from_image

CARPETA_PRUEBAS = RAIZ / "tests" / "solo-pruebas" / "100v1"
PLANTILLA = RAIZ / "plantillas" / "academia100v1"
SALIDA = RAIZ / "uploads" / "debug" / "100v1_tests"


def probar_imagen(ruta_img: Path, idx: int) -> dict:
    """Procesa una imagen y retorna resultado resumido."""
    print(f"\n{'='*70}")
    print(f"[{idx}] {ruta_img.name}")
    print(f"{'='*70}")

    # Leer imagen para diagnóstico previo
    img = cv2.imread(str(ruta_img))
    if img is None:
        print(f"  ERROR: No se pudo leer la imagen")
        return {"archivo": ruta_img.name, "ok": False, "error": "No se pudo leer"}

    h, w = img.shape[:2]
    print(f"  Dimensiones: {w}x{h}")

    # Detectar
    resultado = detect_answers_from_image(
        image_path=ruta_img,
        output_root=SALIDA,
        template_workspace=PLANTILLA,
    )

    if not resultado["ok"]:
        print(f"  ERROR: {resultado.get('error', 'desconocido')}")
        return {
            "archivo": ruta_img.name,
            "ok": False,
            "error": resultado.get("error"),
            "dim": f"{w}x{h}",
        }

    answers = resultado["answers"]
    if answers is None:
        print(f"  ERROR: answers es None")
        return {"archivo": ruta_img.name, "ok": False, "error": "answers None"}

    # Procesar respuestas
    n_preguntas = 0
    n_marcadas = 0
    n_vacias = 0
    n_multi = 0
    dni_digits = []

    for key, value in sorted(answers.items()):
        if key.startswith("q"):
            n_preguntas += 1
            if value and value.strip():
                n_marcadas += 1
                if len(value.strip()) > 1:
                    n_multi += 1
            else:
                n_vacias += 1
        elif key.startswith("d"):
            dni_digits.append((key, value))

    dni = "".join(v for _, v in sorted(dni_digits) if v and v.strip())

    print(f"  Preguntas: {n_preguntas}")
    print(f"  Marcadas:  {n_marcadas}  |  Vacías: {n_vacias}  |  Multi: {n_multi}")
    print(f"  DNI:       {dni or '(vacío)'}")

    # Mostrar primeras 10 respuestas
    print(f"  Primeras respuestas:")
    for i in range(1, min(11, n_preguntas + 1)):
        val = answers.get(f"q{i}", "")
        print(f"    q{i:>3}: {val or '-'}")

    # Debug positions
    debug = resultado.get("debug_positions") or (
        answers.get("_debug_positions") if isinstance(answers, dict) else None
    )

    return {
        "archivo": ruta_img.name,
        "ok": True,
        "dim": f"{w}x{h}",
        "preguntas": n_preguntas,
        "marcadas": n_marcadas,
        "vacias": n_vacias,
        "multi": n_multi,
        "dni": dni,
    }


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)

    # Determinar imágenes a probar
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
    print(f"Imágenes:  {len(rutas)} en {CARPETA_PRUEBAS}")

    resultados = []
    for i, ruta in enumerate(rutas, 1):
        res = probar_imagen(ruta, i)
        resultados.append(res)

    # Resumen final
    print(f"\n{'='*70}")
    print("RESUMEN FINAL")
    print(f"{'='*70}")
    print(f"{'Archivo':<20} {'OK':>3} {'Dim':>12} {'Preg':>5} {'Marc':>5} {'Vac':>4} {'Multi':>5} {'DNI':>10}")
    print("-" * 70)
    for r in resultados:
        if r["ok"]:
            print(f"{r['archivo']:<20} {'✓':>3} {r['dim']:>12} {r['preguntas']:>5} "
                  f"{r['marcadas']:>5} {r['vacias']:>4} {r['multi']:>5} {r['dni'] or '-':>10}")
        else:
            err = (r.get("error") or "")[:30]
            print(f"{r['archivo']:<20} {'✗':>3} {r.get('dim', '?'):>12} {err}")

    ok_count = sum(1 for r in resultados if r["ok"])
    print(f"\nTotal: {ok_count}/{len(resultados)} exitosas")

    # Guardar JSON
    out_json = SALIDA / "resultados.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(resultados, f, indent=2, ensure_ascii=False)
    print(f"Resultados guardados en: {out_json}")


if __name__ == "__main__":
    main()
