"""Herramienta para probar la API enviando una cartilla seleccionada por dialogo o ruta."""

from __future__ import annotations

import http.client
import json
import mimetypes
import sys
import uuid
from pathlib import Path

API_HOST = "localhost"
API_PORT = 8100
MODELO_DEFAULT = "cartilla30"


def _seleccionar_archivo() -> Path | None:
    """Abre el dialogo nativo de Windows para seleccionar archivo."""
    import subprocess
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

    conn = http.client.HTTPConnection(API_HOST, API_PORT, timeout=30)
    conn.request("POST", "/api/detectar", body=body, headers={"Content-Type": ct})
    resp = conn.getresponse()
    data = json.loads(resp.read())

    print(f"Status HTTP: {resp.status}")
    print()

    if not data.get("ok"):
        print(f"ERROR: {data.get('error') or data.get('detail')}")
        return

    print(f"Deteccion exitosa: {data['num_preguntas']} preguntas")
    print()
    print("  #  | Respuesta")
    print("-----|----------")
    for r in data["respuestas"]:
        letra = r["detectada"] or "-"
        print(f"  {r['numero']:>2} | {letra}")

    print()
    tiene_img = "SI" if data.get("imagen_verificada") else "NO"
    print(f"Imagen verificada: {tiene_img}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        ruta = Path(sys.argv[1])
        modelo = sys.argv[2] if len(sys.argv) > 2 else MODELO_DEFAULT
    else:
        print("Selecciona la imagen de la cartilla...")
        ruta = _seleccionar_archivo()
        if not ruta:
            print("No se selecciono archivo.")
            sys.exit(0)
        modelo = MODELO_DEFAULT

    enviar(ruta, modelo)
