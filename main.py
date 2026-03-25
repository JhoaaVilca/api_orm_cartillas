"""
Punto de entrada: levanta la API de detección OMR.
Ejecutar API: .\venv\Scripts\python.exe main.py --port 8100 --reload
Ejecutar tests: .\venv\Scripts\python.exe -m pytest tests/ -v
"""

import argparse

import uvicorn

from zipdetector.api.app import app


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ZipgradeDetectorIA -- API de deteccion OMR",
    )
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8100, help="Puerto (default: 8100)")
    parser.add_argument("--reload", action="store_true", help="Auto-reload en desarrollo")
    args = parser.parse_args()

    print(f"Iniciando API en http://{args.host}:{args.port}")
    print(f"Documentacion: http://{args.host}:{args.port}/docs")

    if args.reload:
        uvicorn.run("zipdetector.api.app:app", host=args.host, port=args.port, reload=True)
    else:
        uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
