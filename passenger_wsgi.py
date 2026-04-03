"""WSGI entrypoint for cPanel Passenger.

This adapter allows running the FastAPI ASGI app inside Python App hosting
environments that expect a WSGI callable named ``application``.
"""

from __future__ import annotations

import os
import sys

from a2wsgi import ASGIMiddleware


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from zipdetector.api.app import app as asgi_app


application = ASGIMiddleware(asgi_app)
