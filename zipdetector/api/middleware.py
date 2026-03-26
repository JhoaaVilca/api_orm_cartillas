"""Middleware de logging, autenticacion por API key y rate limiting."""

from __future__ import annotations

import json
import logging
import time
import uuid
from datetime import date
from pathlib import Path

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from zipdetector.configuracion import LOG_DIR, RUTA_API_KEYS

logger = logging.getLogger("zipdetector")

RUTAS_PUBLICAS = {"/api/salud", "/docs", "/openapi.json", "/redoc"}
PREFIJOS_PUBLICOS = ("/uploads/",)

_api_keys: dict[str, dict] = {}
_contadores: dict[str, dict] = {}


def _cargar_api_keys() -> dict[str, dict]:
    if not RUTA_API_KEYS.is_file():
        return {}
    try:
        data = json.loads(RUTA_API_KEYS.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        logger.warning("No se pudo leer %s", RUTA_API_KEYS)
        return {}


def recargar_api_keys() -> None:
    global _api_keys
    _api_keys = _cargar_api_keys()
    logger.info("API keys cargadas: %d", len(_api_keys))


def _auth_habilitada() -> bool:
    return bool(_api_keys)


def _verificar_limite(key_id: str, limite_diario: int) -> tuple[bool, int]:
    """Retorna (permitido, restantes). limite_diario=0 significa sin limite."""
    if limite_diario <= 0:
        return True, -1

    hoy = date.today().isoformat()
    estado = _contadores.get(key_id)

    if estado is None or estado["fecha"] != hoy:
        _contadores[key_id] = {"fecha": hoy, "count": 0}
        estado = _contadores[key_id]

    restantes = limite_diario - estado["count"]
    if restantes <= 0:
        return False, 0

    estado["count"] += 1
    return True, restantes - 1


def _configurar_logging() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(LOG_DIR / "api.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter(
        '{"ts":"%(asctime)s","level":"%(levelname)s","name":"%(name)s","msg":"%(message)s"}'
    ))
    root = logging.getLogger("zipdetector")
    if not root.handlers:
        root.setLevel(logging.INFO)
        root.addHandler(handler)
        root.addHandler(logging.StreamHandler())


class RequestMiddleware(BaseHTTPMiddleware):
    """Middleware que agrega request_id, loguea requests, valida API key y aplica rate limiting."""

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = uuid.uuid4().hex[:12]
        inicio = time.time()

        path = request.url.path
        method = request.method

        es_publica = path in RUTAS_PUBLICAS or any(path.startswith(p) for p in PREFIJOS_PUBLICOS)

        api_key_id = ""
        if _auth_habilitada() and not es_publica and path.startswith("/api/"):
            api_key_header = request.headers.get("x-api-key", "")
            key_info = _api_keys.get(api_key_header)

            if not key_info or not key_info.get("activa", True):
                return JSONResponse(
                    status_code=401,
                    content={"detail": "API key invalida o inactiva."},
                    headers={"X-Request-ID": request_id},
                )

            api_key_id = key_info.get("nombre", api_key_header[:8])
            limite = key_info.get("limite_diario", 0)
            permitido, restantes = _verificar_limite(api_key_header, limite)

            if not permitido:
                return JSONResponse(
                    status_code=429,
                    content={"detail": f"Limite diario alcanzado ({limite} requests/dia)."},
                    headers={
                        "X-Request-ID": request_id,
                        "X-RateLimit-Limit": str(limite),
                        "X-RateLimit-Remaining": "0",
                    },
                )

        response = await call_next(request)

        duracion_ms = round((time.time() - inicio) * 1000, 1)
        response.headers["X-Request-ID"] = request_id

        if _auth_habilitada() and api_key_id:
            key_header = request.headers.get("x-api-key", "")
            key_info = _api_keys.get(key_header, {})
            limite = key_info.get("limite_diario", 0)
            if limite > 0:
                estado = _contadores.get(key_header, {})
                restantes = max(0, limite - estado.get("count", 0))
                response.headers["X-RateLimit-Limit"] = str(limite)
                response.headers["X-RateLimit-Remaining"] = str(restantes)

        if path.startswith("/api/"):
            logger.info(
                "%s %s %s %dms key=%s rid=%s",
                method, path, response.status_code, duracion_ms,
                api_key_id or "-", request_id,
            )

        return response
