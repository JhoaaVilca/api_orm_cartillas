r"""
Punto de entrada: levanta la API de deteccion OMR.
Ejecutar API: .\venv\Scripts\python.exe main.py --port 8100 --reload
Produccion:   .\venv\Scripts\python.exe main.py --workers 4
Ejecutar tests: .\venv\Scripts\python.exe -m pytest tests/ -v
"""

import argparse
import sys

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ZipgradeDetectorIA -- API de deteccion OMR",
    )
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8100, help="Puerto (default: 8100)")
    parser.add_argument("--reload", action="store_true", help="Auto-reload en desarrollo")
    parser.add_argument("--workers", type=int, default=1, help="Numero de workers (default: 1, produccion: 4)")
    args = parser.parse_args()

    print(f"Iniciando API en http://{args.host}:{args.port}")
    print(f"Documentacion: http://{args.host}:{args.port}/docs")
    if args.workers > 1:
        print(f"Workers: {args.workers}")

    if args.reload:
        uvicorn.run("zipdetector.api.app:app", host=args.host, port=args.port, reload=True)
    elif args.workers > 1:
        uvicorn.run(
            "zipdetector.api.app:app",
            host=args.host,
            port=args.port,
            workers=args.workers,
        )
    else:
        from zipdetector.api.app import app
        uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
