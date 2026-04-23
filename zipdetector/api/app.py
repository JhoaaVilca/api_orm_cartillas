"""API FastAPI -- servicio de deteccion OMR, sin dependencia de base de datos."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import tempfile
import traceback
from contextlib import asynccontextmanager
from pathlib import Path

# ── Limitar threads de OpenCV ANTES de importarlo en cualquier modulo ──
# En shared hosting (Banahosting), OpenCV usa todos los cores disponibles
# por defecto, agotando el limite de procesos del hosting.
_CV_THREADS = int(os.environ.get("OPENCV_NUM_THREADS", "1"))
os.environ["OPENBLAS_NUM_THREADS"] = str(_CV_THREADS)
os.environ["MKL_NUM_THREADS"] = str(_CV_THREADS)
os.environ["OMP_NUM_THREADS"] = str(_CV_THREADS)
try:
    import cv2
    cv2.setNumThreads(_CV_THREADS)
except ImportError:
    pass

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from zipdetector.api.imagen_revision import (
    generar_imagen_revision,
    guardar_imagen_debug,
    limpiar_debug_antiguos,
)
from zipdetector.api.middleware import (
    RequestMiddleware,
    _configurar_logging,
    recargar_api_keys,
)
from zipdetector.api.modelos import (
    CalificacionResponse,
    CalidadImagenResponse,
    DeteccionResponse,
    PlantillaInfo,
    PlantillasResponse,
    ResumenCalificacion,
    RespuestaPregunta,
    RevisionResponse,
    SaludResponse,
)
from zipdetector.configuracion import (
    EXTENSIONES_IMAGEN,
    INTERVALO_LIMPIEZA_HORAS,
    MAX_IMAGEN_BYTES,
    NOMBRE_PLANTILLA,
    RUTA_PLANTILLAS,
    RUTA_UPLOADS,
)

logger = logging.getLogger("zipdetector")

# ── Control de concurrencia para shared hosting ───────────────────
# En Banahosting/Passenger, limitar a 1 evita que se disparen
# threads pesados de OpenCV que agotan los recursos del host.
_MAX_CONCURRENT_OMR = int(os.environ.get("OMR_MAX_CONCURRENT", "1"))
_omr_semaphore: asyncio.Semaphore | None = None

# Threading lock (funciona bajo WSGI donde el semaforo async puede no servir)
import threading
_omr_lock = threading.Semaphore(_MAX_CONCURRENT_OMR)

# Cooldown entre detecciones (segundos) para no saturar CPU en shared hosting.
# En hosting poner 0.5-1.0; en Docker/dedicado dejar 0.
_OMR_COOLDOWN = float(os.environ.get("OMR_COOLDOWN_SECONDS", "0.3"))


def _get_omr_semaphore() -> asyncio.Semaphore:
    """Lazy init del semaforo (necesita event loop activo)."""
    global _omr_semaphore
    if _omr_semaphore is None:
        _omr_semaphore = asyncio.Semaphore(_MAX_CONCURRENT_OMR)
    return _omr_semaphore


def _extraer_calidad(resultado: dict) -> tuple[CalidadImagenResponse | None, dict | None]:
    """Extrae calidad_imagen y calidad_alineacion del resultado de detección."""
    calidad_img = None
    ci = resultado.get("calidad_imagen")
    if ci and isinstance(ci, dict):
        calidad_img = CalidadImagenResponse(**ci)
    calidad_alin = resultado.get("calidad_alineacion")
    return calidad_img, calidad_alin


async def _tarea_limpieza_periodica() -> None:
    while True:
        limpiar_debug_antiguos()
        await asyncio.sleep(INTERVALO_LIMPIEZA_HORAS * 3600)


_ES_PASSENGER = bool(os.environ.get("PASSENGER_APP_ENV") or os.environ.get("PASSENGER_BASE_URI"))


@asynccontextmanager
async def _lifespan(app: FastAPI):
    _configurar_logging()
    recargar_api_keys()
    limpiar_debug_antiguos()
    # Bajo Passenger/WSGI no hay event loop persistente; la tarea asyncio no sirve.
    if not _ES_PASSENGER:
        asyncio.create_task(_tarea_limpieza_periodica())
    yield


app = FastAPI(
    title="ZipgradeDetectorIA",
    description="Servicio de deteccion OMR para cartillas de respuestas. "
                "Recibe imagen, devuelve respuestas detectadas. Sin dependencia de BD.",
    version="1.0.0",
    lifespan=_lifespan,
)

app.add_middleware(RequestMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

RUTA_UPLOADS.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(RUTA_UPLOADS)), name="uploads")


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

FORMATOS_MIME = {
    "image/png", "image/jpeg", "image/jpg",
    "application/octet-stream",
}


def _validar_imagen(imagen: UploadFile, contenido: bytes) -> None:
    """Valida formato y tamano de la imagen subida."""
    if not contenido:
        raise HTTPException(status_code=400, detail="La imagen esta vacia.")

    if len(contenido) > MAX_IMAGEN_BYTES:
        mb = MAX_IMAGEN_BYTES // (1024 * 1024)
        raise HTTPException(status_code=413, detail=f"La imagen excede el limite de {mb} MB.")

    nombre = (imagen.filename or "").lower()
    extension_ok = any(nombre.endswith(ext) for ext in EXTENSIONES_IMAGEN)
    mime_ok = imagen.content_type in FORMATOS_MIME if imagen.content_type else True

    if not extension_ok and not mime_ok:
        raise HTTPException(
            status_code=400,
            detail=f"Formato no soportado. Usa: {', '.join(EXTENSIONES_IMAGEN)}",
        )


def _validar_modelo(modelo: str) -> Path:
    """Verifica que el modelo exista y tenga template.json."""
    workspace = RUTA_PLANTILLAS / modelo
    plantilla = workspace / NOMBRE_PLANTILLA
    if not plantilla.is_file():
        disponibles = [
            d.name for d in RUTA_PLANTILLAS.iterdir()
            if d.is_dir() and (d / NOMBRE_PLANTILLA).is_file()
        ] if RUTA_PLANTILLAS.is_dir() else []
        raise HTTPException(
            status_code=404,
            detail=f"Modelo '{modelo}' no encontrado. Disponibles: {disponibles}",
        )
    return workspace


def _listar_plantillas() -> list[PlantillaInfo]:
    if not RUTA_PLANTILLAS.is_dir():
        return []
    resultado = []
    for sub in sorted(RUTA_PLANTILLAS.iterdir()):
        if not sub.is_dir():
            continue
        plantilla = sub / NOMBRE_PLANTILLA
        if not plantilla.is_file():
            continue
        try:
            data = json.loads(plantilla.read_text(encoding="utf-8"))
            cols = data.get("outputColumns", [])
            num = 0
            for col in cols:
                if not col.startswith("q"):
                    continue
                if ".." in col:
                    parts = col.replace("q", "").split("..")
                    num = max(num, int(parts[1]))
                else:
                    num += 1
        except Exception:
            num = 0
        resultado.append(PlantillaInfo(
            nombre=sub.name,
            num_preguntas=num,
            tiene_config=(sub / "config.json").is_file(),
        ))
    return resultado


def _detectar_imagen(contenido: bytes, nombre: str, workspace: Path, preprocesar: bool = False) -> dict:
    """Guarda imagen temporal, ejecuta deteccion, devuelve resultado + imagen verificada.

    Usa _omr_lock (threading.Semaphore) para serializar el trabajo pesado de CPU.
    Bajo WSGI/Passenger, el semaforo async no es confiable; este lock sí.
    """
    import gc
    import time
    from src.single_image import detect_answers_from_image

    _omr_lock.acquire()
    try:
        sufijo = Path(nombre).suffix or ".png"
        with tempfile.NamedTemporaryFile(suffix=sufijo, delete=False) as tmp:
            tmp.write(contenido)
            tmp_path = Path(tmp.name)

        efectivo_workspace = workspace
        tmp_template_path = None
        if preprocesar:
            tpl_path = workspace / NOMBRE_PLANTILLA
            if tpl_path.is_file():
                tpl_data = json.loads(tpl_path.read_text(encoding="utf-8"))
                nombres_existentes = {p.get("name") for p in tpl_data.get("preProcessors", [])}
                if "CropPage" not in nombres_existentes:
                    tpl_data.setdefault("preProcessors", []).insert(0, {"name": "CropPage"})
                    tmp_ws = Path(tempfile.mkdtemp(prefix="omr_prep_"))
                    for f in workspace.iterdir():
                        if f.is_file():
                            (tmp_ws / f.name).write_bytes(f.read_bytes())
                    (tmp_ws / NOMBRE_PLANTILLA).write_text(
                        json.dumps(tpl_data, indent=2), encoding="utf-8"
                    )
                    efectivo_workspace = tmp_ws
                    tmp_template_path = tmp_ws

        try:
            with tempfile.TemporaryDirectory(prefix="omr_api_") as out_dir:
                out_path = Path(out_dir)
                resultado = detect_answers_from_image(
                    image_path=tmp_path,
                    output_root=out_path,
                    template_workspace=efectivo_workspace,
                )

                imagen_b64 = None
                if resultado.get("ok"):
                    checked_dir = None
                    for d in out_path.rglob("CheckedOMRs"):
                        checked_dir = d
                        break
                    if checked_dir:
                        for img_file in checked_dir.iterdir():
                            if img_file.is_file() and img_file.suffix.lower() in EXTENSIONES_IMAGEN:
                                imagen_b64 = base64.b64encode(img_file.read_bytes()).decode("ascii")
                                break

                resultado["_imagen_verificada_b64"] = imagen_b64
                return resultado
        finally:
            tmp_path.unlink(missing_ok=True)
            if tmp_template_path and tmp_template_path.is_dir():
                import shutil
                shutil.rmtree(tmp_template_path, ignore_errors=True)
    finally:
        # Liberar memoria agresivamente y dar cooldown al CPU
        gc.collect()
        _omr_lock.release()
        if _OMR_COOLDOWN > 0:
            time.sleep(_OMR_COOLDOWN)


def _columnas_solo_preguntas(resultado: dict) -> list[str]:
    """Orden de columnas q1..qN sin incluir d0..d8 ni otras claves del OMR."""
    answers = resultado.get("answers") or {}
    orden = resultado.get("output_columns_order")
    if orden:
        qs = [c for c in orden if c.startswith("q")]
        if qs:
            return qs
    return sorted(
        (k for k in answers if k.startswith("q")),
        key=lambda k: int(k.replace("q", "")),
    )


def _extraer_respuestas(resultado: dict) -> list[RespuestaPregunta]:
    answers = resultado.get("answers") or {}
    columnas = _columnas_solo_preguntas(resultado)
    return [
        RespuestaPregunta(numero=int(col.replace("q", "")), detectada=answers.get(col, ""))
        for col in columnas
    ]


def _extraer_dni(resultado: dict) -> str | None:
    """Concatena digitos d0..d8 del resultado OMR para formar el DNI.

    Retorna None si no hay columnas de digitos en el resultado.
    Retorna cadena vacia si todas las columnas estan vacias.
    """
    from collections import Counter

    answers = resultado.get("answers") or {}
    columnas = resultado.get("output_columns_order") or []
    digit_cols = sorted(
        [c for c in columnas if c.startswith("d") and c[1:].isdigit()],
        key=lambda c: int(c[1:]),
    )
    if not digit_cols:
        return None

    resolved_digits = []
    for col in digit_cols:
        raw_value = str(answers.get(col, "") or "").strip()
        if not raw_value:
            resolved_digits.append("")
            continue

        # Si hay multi-marca, tomamos el digito más frecuente; sino el solo.
        digits = [ch for ch in raw_value if ch.isdigit()]
        if not digits:
            resolved_digits.append("")
            continue

        if len(digits) == 1:
            resolved_digits.append(digits[0])
            continue

        freq = Counter(digits)
        resolved_digits.append(freq.most_common(1)[0][0])

    if not any(resolved_digits):
        return ""

    dni = "".join(resolved_digits)
    return dni


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/salud", response_model=SaludResponse, tags=["Sistema"])
def salud():
    """Health check: motor cargado, plantillas disponibles."""
    return SaludResponse(plantillas_disponibles=len(_listar_plantillas()))


@app.get("/api/plantillas", response_model=PlantillasResponse, tags=["Plantillas"])
def listar_plantillas():
    """Lista los modelos de examen disponibles en plantillas/."""
    return PlantillasResponse(plantillas=_listar_plantillas())


@app.get("/api/plantilla-preview/{modelo}", tags=["Plantillas"])
def plantilla_preview(modelo: str):
    """Sirve la imagen de referencia/preview de una plantilla."""
    from fastapi.responses import FileResponse

    workspace = RUTA_PLANTILLAS / modelo
    if not workspace.is_dir():
        raise HTTPException(status_code=404, detail=f"Modelo '{modelo}' no encontrado.")

    EXTENSIONES_PREVIEW = (".png", ".jpg", ".jpeg", ".webp")
    for f in sorted(workspace.iterdir()):
        if f.is_file() and f.name.startswith("plantilla_") and f.suffix.lower() in EXTENSIONES_PREVIEW:
            return FileResponse(str(f), media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})
    for f in sorted(workspace.iterdir()):
        if f.is_file() and f.name.startswith("planilla") and f.suffix.lower() in EXTENSIONES_PREVIEW:
            return FileResponse(str(f), media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})
    for f in sorted(workspace.iterdir()):
        if f.is_file() and f.suffix.lower() in EXTENSIONES_PREVIEW and "calibracion" not in f.name and "diagnostico" not in f.name and "_diag" not in f.name:
            return FileResponse(str(f), media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})

    raise HTTPException(status_code=404, detail=f"No hay imagen preview para '{modelo}'.")


@app.post("/api/detectar", response_model=DeteccionResponse, tags=["Deteccion"])
async def detectar(
    imagen: UploadFile = File(description="Imagen de la cartilla (PNG/JPG)"),
    modelo: str = Form(default="cartilla30", description="Nombre del modelo en plantillas/"),
    incluir_imagen: bool = Form(default=True, description="Incluir imagen verificada base64 en la respuesta"),
    preprocesar: bool = Form(default=False, description="Activar CropPage para fotos de celular"),
):
    """
    Recibe imagen de cartilla, devuelve respuestas detectadas.
    No requiere clave ni base de datos.
    """
    contenido = await imagen.read()
    _validar_imagen(imagen, contenido)
    workspace = _validar_modelo(modelo)

    try:
        async with _get_omr_semaphore():
            resultado = await run_in_threadpool(_detectar_imagen, contenido, imagen.filename or "upload.png", workspace, preprocesar)
    except Exception as e:
        traceback.print_exc()
        return DeteccionResponse(ok=False, error=f"Error interno: {e}", modelo=modelo)

    if not resultado.get("ok"):
        calidad_img, calidad_alin = _extraer_calidad(resultado)
        return DeteccionResponse(
            ok=False,
            error=resultado.get("error", "Error en deteccion"),
            modelo=modelo,
            calidad_imagen=calidad_img,
            calidad_alineacion=calidad_alin,
        )

    respuestas = _extraer_respuestas(resultado)
    dni = _extraer_dni(resultado)
    calidad_img, calidad_alin = _extraer_calidad(resultado)
    return DeteccionResponse(
        ok=True,
        modelo=modelo,
        num_preguntas=len(respuestas),
        respuestas=respuestas,
        dni=dni,
        imagen_verificada=resultado.get("_imagen_verificada_b64") if incluir_imagen else None,
        calidad_imagen=calidad_img,
        calidad_alineacion=calidad_alin,
        debug_positions=resultado.get("_debug_positions"),
    )


def _calificar_respuestas(
    resultado: dict,
    clave_num: dict[int, str],
    puntos_correcto: float,
    puntos_incorrecto: float,
) -> tuple[list[RespuestaPregunta], ResumenCalificacion]:
    """Compara respuestas detectadas con la clave y genera la lista calificada.

    Multi-marca (2+ letras en una pregunta) se considera invalida (marca 'I').
    """
    answers = resultado.get("answers") or {}
    columnas = _columnas_solo_preguntas(resultado)

    respuestas: list[RespuestaPregunta] = []
    correctas = incorrectas = invalidas = sin_respuesta = 0
    puntaje = 0.0

    for col in columnas:
        num = int(col.replace("q", ""))
        detectada = (answers.get(col, "") or "").strip().upper()
        correcta = clave_num.get(num, "")
        correctas_posibles = [s.strip().upper() for s in str(correcta).replace("|", ",").split(",") if s.strip()]

        if not detectada:
            puntos = 0.0
            marca = ""
            sin_respuesta += 1
        elif len(detectada) > 1:
            puntos = puntos_incorrecto
            marca = "I"
            invalidas += 1
        elif not correcta:
            puntos = 0.0
            marca = ""
        elif detectada in correctas_posibles:
            puntos = puntos_correcto
            marca = "C"
            correctas += 1
        else:
            puntos = puntos_incorrecto
            marca = "X"
            incorrectas += 1

        puntaje += puntos
        respuestas.append(RespuestaPregunta(
            numero=num,
            detectada=detectada,
            correcta=correcta or None,
            puntos=puntos,
            marca=marca or None,
        ))

    resumen = ResumenCalificacion(
        correctas=correctas,
        incorrectas=incorrectas,
        invalidas=invalidas,
        sin_respuesta=sin_respuesta,
        puntaje=round(puntaje, 2),
        puntaje_posible=0.0,
        porcentaje=0.0,
    )
    return respuestas, resumen


def _parsear_clave(clave: str) -> dict[int, str]:
    """Parsea la clave JSON y retorna dict {numero: letra}."""
    try:
        clave_dict = json.loads(clave)
        if not isinstance(clave_dict, dict):
            raise ValueError("Se esperaba un objeto JSON")
        return {int(k): v.strip().upper() for k, v in clave_dict.items() if v}
    except (json.JSONDecodeError, TypeError, ValueError, AttributeError):
        raise HTTPException(status_code=400, detail='La clave debe ser JSON valido: {"1":"B","2":"E",...}')


@app.post("/api/calificar", response_model=CalificacionResponse, tags=["Deteccion"])
async def calificar(
    imagen: UploadFile = File(description="Imagen de la cartilla (PNG/JPG)"),
    modelo: str = Form(default="cartilla30", description="Nombre del modelo en plantillas/"),
    clave: str = Form(description='Clave de respuestas JSON: {"1":"B","2":"E",...}'),
    puntos_correcto: float = Form(default=4.0, description="Puntos por respuesta correcta"),
    puntos_incorrecto: float = Form(default=-1.0, description="Puntos por respuesta incorrecta"),
    puntaje_posible: float = Form(default=100.0, description="Puntaje maximo posible"),
    incluir_imagen: bool = Form(default=True, description="Incluir imagen verificada base64 en la respuesta"),
    preprocesar: bool = Form(default=False, description="Activar CropPage para fotos de celular"),
):
    """
    Recibe imagen + clave. Detecta respuestas, compara y califica.
    El cliente envia la clave; el servicio no consulta ninguna BD.
    """
    contenido = await imagen.read()
    _validar_imagen(imagen, contenido)
    workspace = _validar_modelo(modelo)
    clave_num = _parsear_clave(clave)

    try:
        async with _get_omr_semaphore():
            resultado = await run_in_threadpool(_detectar_imagen, contenido, imagen.filename or "upload.png", workspace, preprocesar)
    except Exception as e:
        traceback.print_exc()
        return CalificacionResponse(ok=False, error=f"Error interno: {e}", modelo=modelo)

    if not resultado.get("ok"):
        calidad_img, calidad_alin = _extraer_calidad(resultado)
        return CalificacionResponse(
            ok=False,
            error=resultado.get("error", "Error en deteccion"),
            modelo=modelo,
            calidad_imagen=calidad_img,
            calidad_alineacion=calidad_alin,
        )

    respuestas, resumen = _calificar_respuestas(resultado, clave_num, puntos_correcto, puntos_incorrecto)
    resumen.puntaje_posible = puntaje_posible
    resumen.porcentaje = round(resumen.puntaje / puntaje_posible * 100, 2) if puntaje_posible > 0 else 0.0

    dni = _extraer_dni(resultado)
    calidad_img, calidad_alin = _extraer_calidad(resultado)
    return CalificacionResponse(
        ok=True,
        modelo=modelo,
        num_preguntas=len(respuestas),
        respuestas=respuestas,
        dni=dni,
        resumen=resumen,
        imagen_verificada=resultado.get("_imagen_verificada_b64") if incluir_imagen else None,
        calidad_imagen=calidad_img,
        calidad_alineacion=calidad_alin,
        debug_positions=resultado.get("_debug_positions"),
    )


@app.post("/api/revisar", response_model=RevisionResponse, tags=["Deteccion"])
async def revisar(
    imagen: UploadFile = File(description="Imagen de la cartilla (PNG/JPG)"),
    modelo: str = Form(default="cartilla30", description="Nombre del modelo en plantillas/"),
    clave: str = Form(description='Clave de respuestas JSON: {"1":"B","2":"E",...}'),
    puntos_correcto: float = Form(default=4.0, description="Puntos por respuesta correcta"),
    puntos_incorrecto: float = Form(default=-1.0, description="Puntos por respuesta incorrecta"),
    puntaje_posible: float = Form(default=100.0, description="Puntaje maximo posible"),
    preprocesar: bool = Form(default=False, description="Activar CropPage para fotos de celular"),
):
    """
    Igual que /api/calificar pero ademas genera una imagen con circulos
    verde (correcta) / rojo (incorrecta o invalida) y la guarda en uploads/debug/.
    Retorna la URL de la imagen para visualizacion directa.
    """
    contenido = await imagen.read()
    _validar_imagen(imagen, contenido)
    workspace = _validar_modelo(modelo)
    clave_num = _parsear_clave(clave)

    try:
        async with _get_omr_semaphore():
            resultado = await run_in_threadpool(_detectar_imagen, contenido, imagen.filename or "upload.png", workspace, preprocesar)
    except Exception as e:
        traceback.print_exc()
        return RevisionResponse(ok=False, error=f"Error interno: {e}", modelo=modelo)

    if not resultado.get("ok"):
        calidad_img, calidad_alin = _extraer_calidad(resultado)
        return RevisionResponse(
            ok=False,
            error=resultado.get("error", "Error en deteccion"),
            modelo=modelo,
            calidad_imagen=calidad_img,
            calidad_alineacion=calidad_alin,
        )

    respuestas, resumen = _calificar_respuestas(resultado, clave_num, puntos_correcto, puntos_incorrecto)
    resumen.puntaje_posible = puntaje_posible
    resumen.porcentaje = round(resumen.puntaje / puntaje_posible * 100, 2) if puntaje_posible > 0 else 0.0

    dni = _extraer_dni(resultado)
    calidad_img, calidad_alin = _extraer_calidad(resultado)

    imagen_url = None
    ruta_debug = None
    try:
        png_bytes = generar_imagen_revision(
            contenido,
            modelo,
            [r.model_dump() for r in respuestas],
            dni=dni,
            debug_positions=resultado.get("_debug_positions"),
            aligned_image=resultado.get("_aligned_image"),
        )
        if png_bytes:
            ruta_debug = guardar_imagen_debug(png_bytes, modelo)
            imagen_url = f"/uploads/{ruta_debug}"
    except Exception:
        logger.exception("Fallo al generar o guardar imagen de revision (modelo=%s)", modelo)

    return RevisionResponse(
        ok=True,
        modelo=modelo,
        num_preguntas=len(respuestas),
        respuestas=respuestas,
        dni=dni,
        resumen=resumen,
        imagen_revision_url=imagen_url,
        ruta_debug=ruta_debug,
        calidad_imagen=calidad_img,
        calidad_alineacion=calidad_alin,
        debug_positions=resultado.get("_debug_positions"),
    )
