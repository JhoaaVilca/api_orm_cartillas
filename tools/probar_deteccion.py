r"""Herramienta para probar la API enviando una cartilla seleccionada por dialogo o ruta.

Uso:
    .\venv\Scripts\python.exe tools\probar_deteccion.py
    .\venv\Scripts\python.exe tools\probar_deteccion.py plantillas\cartilla100\planilla100.jpg
    .\venv\Scripts\python.exe tools\probar_deteccion.py mi_foto.jpg cartilla100

    Con --revisar se llama a /api/revisar con clave ficticia:
    .\venv\Scripts\python.exe tools\probar_deteccion.py plantillas\cartilla30\planilla30.jpg --revisar
"""

from __future__ import annotations

import http.client
import json
import mimetypes
import random
import subprocess
import sys
import uuid
from pathlib import Path

import cv2
import numpy as np

API_HOST = "localhost"
API_PORT = 8100
API_KEY = "hosting"
MODELO_DEFAULT = "cartilla30"
MODELOS_DISPONIBLES = {
    "cartilla30", "cartilla100",
    "academia100", "academia100v1", "academia100v2",
    "academia20", "academia50",
}

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent
RUTA_PLANTILLAS = RAIZ_PROYECTO / "plantillas"
RUTA_UPLOADS_TOOLS = RAIZ_PROYECTO / "uploads" / "tools"

# Limite alineado con zipdetector.configuracion.MAX_IMAGEN_BYTES
try:
    from zipdetector.configuracion import MAX_IMAGEN_BYTES as _MAX_BYTES
except ImportError:
    _MAX_BYTES = 25 * 1024 * 1024

FIELD_TYPES = {
    "QTYPE_MCQ4": {"values": ["A", "B", "C", "D"], "direction": "horizontal"},
    "QTYPE_MCQ5": {"values": ["A", "B", "C", "D", "E"], "direction": "horizontal"},
    "QTYPE_INT": {"values": ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"], "direction": "vertical"},
}

VERDE = (0, 220, 0)
VERDE_OSCURO = (0, 160, 0)
ALPHA = 0.45
LETRAS = ["A", "B", "C", "D", "E"]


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


def _mensaje_servidor_no_disponible() -> None:
    print(f"ERROR: No se pudo conectar a http://{API_HOST}:{API_PORT}/")
    print("  Levanta la API antes de usar esta herramienta:")
    print(f"    .\\venv\\Scripts\\python.exe main.py --port {API_PORT}")


def _parsear_cuerpo_json(raw: bytes, status: int) -> dict | None:
    text = raw.decode("utf-8", errors="replace").strip()
    if not text:
        print(f"HTTP {status}: cuerpo vacio.")
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        print(f"HTTP {status}: la respuesta no es JSON (error del servidor o HTML).")
        print(f"  Primeros caracteres: {text[:400]!r}")
        if status >= 500:
            print("  Si acabas de actualizar el codigo, reinicia la API (Ctrl+C en main.py y vuelve a ejecutarlo).")
        return None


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
    global_bub_w, global_bub_h = template["bubbleDimensions"]

    mapa: dict[str, tuple[int, int, int]] = {}
    for bloque in template["fieldBlocks"].values():
        ox, oy = bloque["origin"]
        b_gap = bloque["bubblesGap"]
        l_gap = bloque["labelsGap"]
        field_type = bloque.get("fieldType", "")
        ft_info = FIELD_TYPES.get(field_type)
        valores = ft_info["values"] if ft_info else bloque.get("bubbleValues", [])
        direction = ft_info["direction"] if ft_info else "horizontal"
        etiquetas = _expandir_labels(bloque["fieldLabels"])

        blk_bub = bloque.get("bubbleDimensions")
        bub_w = blk_bub[0] if blk_bub else global_bub_w
        bub_h = blk_bub[1] if blk_bub else global_bub_h
        radio = min(bub_w, bub_h) // 2

        for qi, label in enumerate(etiquetas):
            for vi, valor in enumerate(valores):
                if direction == "vertical":
                    x = ox + qi * l_gap + bub_w // 2
                    y = oy + vi * b_gap + bub_h // 2
                else:
                    x = ox + vi * b_gap + bub_w // 2
                    y = oy + qi * l_gap + bub_h // 2
                mapa[f"{label}_{valor}"] = (x, y, radio)

    return mapa


def _dibujar_resultados(
    ruta_imagen: Path, modelo: str, respuestas: list[dict], dni: str | None = None,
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

    def mark_label_value(label, value, fill_color=VERDE, border_color=VERDE_OSCURO, hint=None):
        clave = f"{label}_{value}"
        pos = mapa.get(clave)
        if pos is None:
            return
        cx, cy, radio = pos
        cv2.circle(overlay, (cx, cy), radio, fill_color, -1)
        cv2.circle(img, (cx, cy), radio, border_color, 2)
        if hint:
            cv2.putText(
                img,
                hint,
                (cx - 10, cy - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )

    for resp in respuestas:
        detectada = resp.get("detectada") or ""
        if not detectada:
            continue
        numero = resp["numero"]
        label = f"q{numero}"
        for letra in detectada:
            mark_label_value(label, letra)

    if dni:
        for idx, digito in enumerate(dni):
            if not digito.isdigit():
                continue
            mark_label_value(
                f"d{idx}",
                digito,
                fill_color=(220, 120, 0),
                border_color=(158, 78, 0),
            )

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
                img,
                letra,
                (cx - 6, cy + 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )

    if dni:
        for idx, digito in enumerate(dni):
            clave = f"d{idx}_{digito}"
            pos = mapa.get(clave)
            if pos is None:
                continue
            cx, cy, radio = pos
            cv2.putText(
                img,
                digito,
                (cx - 6, cy + 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )

    RUTA_UPLOADS_TOOLS.mkdir(parents=True, exist_ok=True)
    out_path = RUTA_UPLOADS_TOOLS / f"resultado_{modelo}.png"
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
    if len(img_bytes) > _MAX_BYTES:
        mb = len(img_bytes) / (1024 * 1024)
        lim = _MAX_BYTES // (1024 * 1024)
        print(f"AVISO: La imagen pesa {mb:.1f} MB; el limite del API es {lim} MB (413 si la subes).")
        print()

    body, ct = _multipart(
        {"modelo": modelo},
        {"imagen": (ruta.name, img_bytes)},
    )

    try:
        conn = http.client.HTTPConnection(API_HOST, API_PORT, timeout=60)
        conn.request("POST", "/api/detectar", body=body, headers={
            "Content-Type": ct, "x-api-key": API_KEY,
        })
        resp = conn.getresponse()
    except ConnectionRefusedError:
        _mensaje_servidor_no_disponible()
        return

    status = resp.status
    raw = resp.read()
    print(f"Status HTTP: {status}")
    print()
    data = _parsear_cuerpo_json(raw, status)

    if data is None:
        return

    if not data.get("ok"):
        print(f"ERROR: {data.get('error') or data.get('detail')}")
        return

    respuestas = data["respuestas"]
    n_marcadas = sum(1 for r in respuestas if r["detectada"])
    n_vacias = sum(1 for r in respuestas if not r["detectada"])
    multi = sum(1 for r in respuestas if len(r["detectada"] or "") > 1)

    print(f"Deteccion exitosa: {data['num_preguntas']} preguntas")
    print(f"  Marcadas: {n_marcadas}  |  Vacias: {n_vacias}  |  Multi-marca: {multi}")

    dni = data.get("dni")
    if dni is not None:
        print(f"  DNI detectado: {dni or '(vacio)'}")

    print()
    print("  #  | Respuesta")
    print("-----|----------")
    for r in respuestas:
        letra = r["detectada"] or "-"
        indicador = " *" if len(r["detectada"] or "") > 1 else ""
        print(f"  {r['numero']:>3} | {letra}{indicador}")

    print()

    debug_positions = data.get("debug_positions")
    if debug_positions:
        print("Debug positions (primero 10):")
        for i, (label, info) in enumerate(sorted(debug_positions.items())):
            if i >= 10:
                break
            print(f"  {label}: {info}")
        if "--debug" in sys.argv:
            debug_path = ruta.parent / f"{ruta.stem}_debug.png"
            img = cv2.imread(str(ruta))
            if img is not None:
                for info in debug_positions.values():
                    if info is None:
                        continue
                    if "selected" in info and info["center"]:
                        cx, cy = info["center"]
                        r = info.get("radius", 10)
                        cv2.circle(img, (cx, cy), r, (0, 0, 255), 2)
                cv2.imwrite(str(debug_path), img)
                print(f"Imagen de debug guardada en: {debug_path}")

    out_path = _dibujar_resultados(ruta, modelo, respuestas, data.get("dni"))
    if out_path:
        print(f"Imagen con resultados: {out_path}")
        _abrir_imagen(out_path)
    else:
        print("No se pudo generar la imagen de resultados.")


def _generar_clave_ficticia(num_preguntas: int) -> dict[str, str]:
    return {str(i): random.choice(LETRAS) for i in range(1, num_preguntas + 1)}


def _num_preguntas_modelo(modelo: str) -> int:
    template_path = RUTA_PLANTILLAS / modelo / "template.json"
    if not template_path.is_file():
        return 30
    data = json.loads(template_path.read_text(encoding="utf-8"))
    total = 0
    for col in data.get("outputColumns", []):
        if not col.startswith("q"):
            continue
        if ".." in col:
            parts = col.replace("q", "").split("..")
            total = max(total, int(parts[1]))
        else:
            total += 1
    return total or 30


def enviar_revision(ruta: Path, modelo: str = MODELO_DEFAULT) -> None:
    if not ruta.is_file():
        print(f"ERROR: No existe el archivo: {ruta}")
        sys.exit(1)

    num_preg = _num_preguntas_modelo(modelo)
    clave = _generar_clave_ficticia(num_preg)

    print(f"Archivo:  {ruta}")
    print(f"Modelo:   {modelo}")
    print(f"Clave:    ficticia ({num_preg} preguntas)")
    print(f"Endpoint: http://{API_HOST}:{API_PORT}/api/revisar")
    print("-" * 60)
    print("Clave ficticia generada:")
    linea = "  "
    for i in range(1, num_preg + 1):
        linea += f"{i}={clave[str(i)]}  "
        if i % 10 == 0:
            print(linea)
            linea = "  "
    if linea.strip():
        print(linea)
    print("-" * 60)

    img_bytes = ruta.read_bytes()
    if len(img_bytes) > _MAX_BYTES:
        mb = len(img_bytes) / (1024 * 1024)
        lim = _MAX_BYTES // (1024 * 1024)
        print(f"AVISO: La imagen pesa {mb:.1f} MB; el limite del API es {lim} MB (413 si la subes).")
        print()

    body, ct = _multipart(
        {"modelo": modelo, "clave": json.dumps(clave)},
        {"imagen": (ruta.name, img_bytes)},
    )

    try:
        conn = http.client.HTTPConnection(API_HOST, API_PORT, timeout=60)
        conn.request("POST", "/api/revisar", body=body, headers={
            "Content-Type": ct, "x-api-key": API_KEY,
        })
        resp = conn.getresponse()
    except ConnectionRefusedError:
        _mensaje_servidor_no_disponible()
        return

    status = resp.status
    raw = resp.read()
    print(f"Status HTTP: {status}")
    print()
    data = _parsear_cuerpo_json(raw, status)

    if data is None:
        return

    if not data.get("ok"):
        print(f"ERROR: {data.get('error') or data.get('detail')}")
        return

    respuestas = data["respuestas"]
    resumen = data.get("resumen", {})

    print(f"Preguntas: {data['num_preguntas']}")
    print(f"  Correctas: {resumen.get('correctas', 0)}  |  Incorrectas: {resumen.get('incorrectas', 0)}  |  "
          f"Invalidas: {resumen.get('invalidas', 0)}  |  Vacias: {resumen.get('sin_respuesta', 0)}")
    print(f"  Puntaje: {resumen.get('puntaje', 0)} / {resumen.get('puntaje_posible', 0)}  "
          f"({resumen.get('porcentaje', 0)}%)")

    dni = data.get("dni")
    if dni is not None:
        print(f"  DNI detectado: {dni or '(vacio)'}")

    print()
    print("   #  | Detectada | Correcta | Resultado")
    print("------|-----------|----------|----------")
    for r in respuestas:
        det = r.get("detectada") or "-"
        cor = r.get("correcta") or "-"
        marca = r.get("marca") or "-"
        resultado_txt = {"C": "OK", "X": "FALLO", "I": "INVALIDA"}.get(marca, "-")
        print(f"  {r['numero']:>3}  |     {det:<5} |    {cor:<5} | {resultado_txt}")

    print()
    debug_positions = data.get("debug_positions")
    if debug_positions:
        print("Debug positions (primero 10):")
        for i, (label, info) in enumerate(sorted(debug_positions.items())):
            if i >= 10:
                break
            print(f"  {label}: {info}")

    url = data.get("imagen_revision_url")
    ruta_debug = data.get("ruta_debug")
    if url:
        print(f"Imagen revision: http://{API_HOST}:{API_PORT}{url}")
    if ruta_debug:
        print(f"Archivo debug:   uploads/{ruta_debug}")


def _inferir_modelo(ruta: Path) -> str | None:
    tokens = {p.lower() for p in ruta.parts} | {ruta.stem.lower()}

    exact_map = {
        "academia100v2": "academia100v2",
        "academia100v1": "academia100v1",
        "100v1": "academia100v1",
        "100v2": "academia100v2",
        "academia100": "academia100",
        "academia50": "academia50",
        "academia20": "academia20",
        "cartilla100": "cartilla100",
        "cartilla30": "cartilla30",
        "cartilla20": "cartilla30",
    }
    for key, modelo in exact_map.items():
        if key in tokens:
            return modelo

    numeric_map = {"100": "cartilla100", "50": "academia50", "30": "cartilla30", "20": "academia20"}
    for key, modelo in numeric_map.items():
        if key in tokens:
            return modelo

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
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    modo_revision = "--revisar" in sys.argv

    if args:
        ruta = Path(args[0])
        if len(args) > 1:
            modelo = args[1]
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

    if modo_revision:
        enviar_revision(ruta, modelo)
    else:
        enviar(ruta, modelo)
