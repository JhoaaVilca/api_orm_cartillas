r"""Herramienta para probar la API enviando una cartilla seleccionada por dialogo o ruta.

Uso:
    .\venv\Scripts\python.exe tools\probar_deteccion.py
    .\venv\Scripts\python.exe tools\probar_deteccion.py plantillas\cartilla100\planilla100.jpg
    .\venv\Scripts\python.exe tools\probar_deteccion.py mi_foto.jpg cartilla100
"""

from __future__ import annotations

import http.client
import json
import mimetypes
import subprocess
import sys
import uuid
from pathlib import Path

import cv2
import numpy as np

API_HOST = "localhost"
API_PORT = 8100
MODELO_DEFAULT = "cartilla30"
MODELOS_DISPONIBLES = {"cartilla30", "cartilla100"}

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent
RUTA_PLANTILLAS = RAIZ_PROYECTO / "plantillas"

FIELD_TYPES = {
    "QTYPE_MCQ4": ["A", "B", "C", "D"],
    "QTYPE_MCQ5": ["A", "B", "C", "D", "E"],
}

VERDE = (0, 220, 0)
VERDE_OSCURO = (0, 160, 0)
ALPHA = 0.45


def _seleccionar_archivo() -> Path | None:
    script = (
        'Add-Type -AssemblyName System.Windows.Forms;'
        '$d = New-Object System.Windows.Forms.OpenFileDialog;'
        '$d.Title = "Seleccionar cartilla";'
        '$d.Filter = "Imagenes (*.png;*.jpg;*.jpeg)|*.png;*.jpg;*.jpeg|Todos (*.*)|*.*";'
        'if ($d.ShowDialog() -eq "OK") { $d.FileName } else { "" }'
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        capture_output=True, text=True, timeout=120,
    )
    ruta = result.stdout.strip()
    return Path(ruta) if ruta else None


def _multipart(fields: dict[str, str], files: dict[str, tuple[str, bytes]]) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts: list[bytes] = []
    for k, v in fields.items():
        parts += [
            f"--{boundary}".encode(),
            f'Content-Disposition: form-data; name="{k}"'.encode(),
            b"", v.encode(),
        ]
    for k, (fname, data) in files.items():
        mime = mimetypes.guess_type(fname)[0] or "application/octet-stream"
        parts += [
            f"--{boundary}".encode(),
            f'Content-Disposition: form-data; name="{k}"; filename="{fname}"'.encode(),
            f"Content-Type: {mime}".encode(),
            b"", data,
        ]
    parts.append(f"--{boundary}--".encode())
    return b"\r\n".join(parts), f"multipart/form-data; boundary={boundary}"


def _expandir_labels(labels: list[str]) -> list[str]:
    resultado = []
    for s in labels:
        if ".." in s:
            prefijo = ""
            for i, c in enumerate(s):
                if c.isdigit():
                    prefijo = s[:i]
                    s = s[i:]
                    break
            partes = s.split("..")
            resultado.extend(f"{prefijo}{n}" for n in range(int(partes[0]), int(partes[1]) + 1))
        else:
            resultado.append(s)
    return resultado


def _construir_mapa_burbujas(modelo: str) -> dict[str, tuple[int, int, int]]:
    """Devuelve {label_opcion: (cx, cy, radio)} para cada burbuja del template."""
    template_path = RUTA_PLANTILLAS / modelo / "template.json"
    if not template_path.is_file():
        return {}

    template = json.loads(template_path.read_text(encoding="utf-8"))
    page_w, page_h = template["pageDimensions"]
    bub_w, bub_h = template["bubbleDimensions"]
    radio = min(bub_w, bub_h) // 2

    mapa: dict[str, tuple[int, int, int]] = {}
    for bloque in template["fieldBlocks"].values():
        ox, oy = bloque["origin"]
        b_gap = bloque["bubblesGap"]
        l_gap = bloque["labelsGap"]
        field_type = bloque.get("fieldType", "")
        valores = FIELD_TYPES.get(field_type, bloque.get("bubbleValues", []))
        etiquetas = _expandir_labels(bloque["fieldLabels"])

        for qi, label in enumerate(etiquetas):
            for vi, valor in enumerate(valores):
                x = ox + vi * b_gap + bub_w // 2
                y = oy + qi * l_gap + bub_h // 2
                clave = f"{label}_{valor}"
                mapa[clave] = (x, y, radio)

    return mapa


def _dibujar_resultados(
    ruta_imagen: Path, modelo: str, respuestas: list[dict],
) -> Path | None:
    mapa = _construir_mapa_burbujas(modelo)
    if not mapa:
        return None

    img = cv2.imread(str(ruta_imagen))
    if img is None:
        return None

    template_path = RUTA_PLANTILLAS / modelo / "template.json"
    template = json.loads(template_path.read_text(encoding="utf-8"))
    page_w, page_h = template["pageDimensions"]

    img = cv2.resize(img, (page_w, page_h), interpolation=cv2.INTER_AREA)
    overlay = img.copy()

    for resp in respuestas:
        detectada = resp.get("detectada") or ""
        if not detectada:
            continue
        numero = resp["numero"]
        label = f"q{numero}"
        for letra in detectada:
            clave = f"{label}_{letra}"
            pos = mapa.get(clave)
            if pos is None:
                continue
            cx, cy, radio = pos
            cv2.circle(overlay, (cx, cy), radio, VERDE, -1)
            cv2.circle(img, (cx, cy), radio, VERDE_OSCURO, 2)

    cv2.addWeighted(overlay, ALPHA, img, 1 - ALPHA, 0, img)

    for resp in respuestas:
        detectada = resp.get("detectada") or ""
        if not detectada:
            continue
        numero = resp["numero"]
        label = f"q{numero}"
        for letra in detectada:
            clave = f"{label}_{letra}"
            pos = mapa.get(clave)
            if pos is None:
                continue
            cx, cy, radio = pos
            cv2.putText(
                img, letra,
                (cx - 6, cy + 5),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA,
            )

    salida = RAIZ_PROYECTO / "salidas"
    salida.mkdir(exist_ok=True)
    out_path = salida / f"resultado_{modelo}.png"
    cv2.imwrite(str(out_path), img)
    return out_path


def _abrir_imagen(ruta: Path) -> None:
    if sys.platform == "win32":
        subprocess.run(["cmd", "/c", "start", "", str(ruta)], capture_output=True)
    else:
        print(f"Imagen guardada en: {ruta}")


def enviar(ruta: Path, modelo: str = MODELO_DEFAULT) -> None:
    if not ruta.is_file():
        print(f"ERROR: No existe el archivo: {ruta}")
        sys.exit(1)

    print(f"Archivo: {ruta}")
    print(f"Modelo:  {modelo}")
    print(f"API:     http://{API_HOST}:{API_PORT}/api/detectar")
    print("-" * 60)

    img_bytes = ruta.read_bytes()
    body, ct = _multipart(
        {"modelo": modelo},
        {"imagen": (ruta.name, img_bytes)},
    )

    conn = http.client.HTTPConnection(API_HOST, API_PORT, timeout=60)
    conn.request("POST", "/api/detectar", body=body, headers={"Content-Type": ct})
    resp = conn.getresponse()
    data = json.loads(resp.read())

    print(f"Status HTTP: {resp.status}")
    print()

    if not data.get("ok"):
        print(f"ERROR: {data.get('error') or data.get('detail')}")
        return

    respuestas = data["respuestas"]
    n_marcadas = sum(1 for r in respuestas if r["detectada"])
    n_vacias = sum(1 for r in respuestas if not r["detectada"])
    multi = sum(1 for r in respuestas if len(r["detectada"] or "") > 1)

    print(f"Deteccion exitosa: {data['num_preguntas']} preguntas")
    print(f"  Marcadas: {n_marcadas}  |  Vacias: {n_vacias}  |  Multi-marca: {multi}")
    print()
    print("  #  | Respuesta")
    print("-----|----------")
    for r in respuestas:
        letra = r["detectada"] or "-"
        indicador = " *" if len(r["detectada"] or "") > 1 else ""
        print(f"  {r['numero']:>3} | {letra}{indicador}")

    print()

    out_path = _dibujar_resultados(ruta, modelo, respuestas)
    if out_path:
        print(f"Imagen con resultados: {out_path}")
        _abrir_imagen(out_path)
    else:
        print("No se pudo generar la imagen de resultados.")


def _inferir_modelo(ruta: Path) -> str | None:
    texto = ruta.name.lower() + "/" + "/".join(p.lower() for p in ruta.parts)
    if "100" in texto or "cartilla100" in texto:
        return "cartilla100"
    if "30" in texto or "cartilla30" in texto:
        return "cartilla30"
    return None


def _elegir_modelo() -> str:
    modelos = sorted(MODELOS_DISPONIBLES)
    print("Modelos disponibles:")
    for i, m in enumerate(modelos, 1):
        default = " (default)" if m == MODELO_DEFAULT else ""
        print(f"  {i}. {m}{default}")
    eleccion = input(f"Modelo [enter={MODELO_DEFAULT}]: ").strip()
    if not eleccion:
        return MODELO_DEFAULT
    if eleccion.isdigit() and 1 <= int(eleccion) <= len(modelos):
        return modelos[int(eleccion) - 1]
    if eleccion in MODELOS_DISPONIBLES:
        return eleccion
    print(f"Modelo no reconocido '{eleccion}', usando {MODELO_DEFAULT}")
    return MODELO_DEFAULT


if __name__ == "__main__":
    if len(sys.argv) > 1:
        ruta = Path(sys.argv[1])
        if len(sys.argv) > 2:
            modelo = sys.argv[2]
        else:
            modelo = _inferir_modelo(ruta) or MODELO_DEFAULT
            print(f"Modelo auto-detectado: {modelo}")
    else:
        print("Selecciona la imagen de la cartilla...")
        ruta = _seleccionar_archivo()
        if not ruta:
            print("No se selecciono archivo.")
            sys.exit(0)
        modelo = _inferir_modelo(ruta)
        if modelo is None:
            modelo = _elegir_modelo()
        else:
            print(f"Modelo auto-detectado: {modelo}")

    enviar(ruta, modelo)
