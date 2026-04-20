"""WSGI entrypoint para cPanel Python App (Banahosting / Passenger).

Carga la app ASGI de FastAPI de forma lazy para evitar fallos de arranque
de Passenger cuando el entorno aun no esta listo.

Passenger en shared hosting puede generar multiples procesos si hay carga.
Para limitar el consumo de RAM (cada proceso carga OpenCV ~200 MB),
se recomienda agregar en .htaccess:

    PassengerMaxInstances 1
    PassengerMinInstances 1
    PassengerMaxRequestQueueSize 20

Con 1 solo proceso, las peticiones se encolan en vez de crear mas procesos.
El semaforo interno (OMR_MAX_CONCURRENT) serializa la deteccion pesada
para evitar picos de CPU/RAM dentro del mismo proceso.
"""

import os
import sys
import traceback

from a2wsgi import ASGIMiddleware


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Señalizar a la API que corre bajo Passenger (WSGI)
os.environ.setdefault("PASSENGER_APP_ENV", "production")

# Limitar threads de OpenCV/numpy en shared hosting
os.environ.setdefault("OPENCV_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

# Cooldown entre detecciones en shared hosting (0.5s)
os.environ.setdefault("OMR_COOLDOWN_SECONDS", "0.5")


_wsgi_app = None
_initialized = False


def _get_wsgi_app():
    global _wsgi_app, _initialized
    if _wsgi_app is None:
        from zipdetector.api.app import app as asgi_app

        _wsgi_app = ASGIMiddleware(asgi_app)

    if not _initialized:
        _initialized = True
        try:
            from zipdetector.api.middleware import _configurar_logging, recargar_api_keys
            from zipdetector.api.imagen_revision import limpiar_debug_antiguos
            _configurar_logging()
            recargar_api_keys()
            limpiar_debug_antiguos()
        except Exception:
            pass  # no bloquear arranque por esto
    return _wsgi_app


def application(environ, start_response):
    """Callable WSGI que delega a FastAPI y muestra error util si falla."""
    try:
        return _get_wsgi_app()(environ, start_response)
    except Exception:
        body = "WSGI bootstrap error\n\n" + traceback.format_exc()
        start_response("500 Internal Server Error", [("Content-Type", "text/plain; charset=utf-8")])
        return [body.encode("utf-8")]
