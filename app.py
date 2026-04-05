"""WSGI entrypoint para cPanel Python App.

Carga la app ASGI de FastAPI de forma lazy para evitar fallos de arranque
de Passenger cuando el entorno aun no esta listo.
"""

import os
import sys
import traceback

from a2wsgi import ASGIMiddleware


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


_wsgi_app = None


def _get_wsgi_app():
    global _wsgi_app
    if _wsgi_app is None:
        from zipdetector.api.app import app as asgi_app

        _wsgi_app = ASGIMiddleware(asgi_app)
    return _wsgi_app


def application(environ, start_response):
    """Callable WSGI que delega a FastAPI y muestra error util si falla."""
    try:
        return _get_wsgi_app()(environ, start_response)
    except Exception:
        body = "WSGI bootstrap error\n\n" + traceback.format_exc()
        start_response("500 Internal Server Error", [("Content-Type", "text/plain; charset=utf-8")])
        return [body.encode("utf-8")]
