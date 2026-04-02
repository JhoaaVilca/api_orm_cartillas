# Plan de Desarrollo -- ZipgradeDetectorIA

## Objetivo

Servicio API REST stateless que detecta respuestas marcadas en cartillas OMR (Optical Mark Recognition) y opcionalmente las califica contra una clave proporcionada por el cliente. **Cero dependencia de base de datos**. El cliente envia imagen, recibe JSON con respuestas, y decide como persistir o transformar los resultados.

Reemplaza a Zipgrade como motor de correccion en el flujo academico del instituto.

## Origen

Motor OMR vendorizado desde [OMRChecker](https://github.com/Udayraj123/OMRChecker) en `src/`. A futuro se reemplazara con logica propia mas ligera.

---

## Arquitectura actual

```
ZIPEXTRACTOR/
|-- main.py                         # Punto de entrada: levanta uvicorn
|-- requirements.txt                # Dependencias Python
|-- .gitignore
|
|-- src/                            # Motor OMR vendorizado (NO tocar salvo bugs)
|   |-- single_image.py             # detect_answers_from_image() + validacion calidad
|   |-- core.py                     # Lectura de burbujas y deteccion de gaps
|   |-- template.py                 # Modelo de plantilla
|   |-- validators/                 # Validacion de calidad de imagen
|   |   |-- quality.py              # Nitidez, brillo, contraste, resolucion
|   |-- processors/                 # Preprocesadores de imagen
|   |   |-- FeatureBasedAlignment.py # Alineacion ORB + validacion homografia
|   |   |-- IlluminationCorrection.py # Correccion de sombras e iluminacion
|   |   |-- CropOnMarkers.py        # Recorte por marcadores fiduciales
|   |   |-- CropPage.py             # Recorte de pagina
|   |-- schemas/                    # Validacion JSON de plantillas
|   |-- utils/                      # Utilidades del motor
|
|-- zipdetector/                    # Logica propia del servicio
|   |-- __init__.py
|   |-- configuracion.py            # RUTA_PLANTILLAS, RUTA_UPLOADS_*, MAX_IMAGEN_BYTES
|   |-- api/
|   |   |-- __init__.py
|   |   |-- app.py                  # FastAPI: 5 endpoints + calidad en respuestas
|   |   |-- modelos.py              # Esquemas Pydantic (incluye CalidadImagenResponse)
|   |   |-- imagen_revision.py      # Generacion de imagen verde/rojo para revision
|   |   |-- middleware.py           # Auth, rate limiting, logging
|
|-- plantillas/                     # Modelos de examen (versionados en git)
|   |-- cartilla30/                 # 30 preguntas, 5 opciones (A-E)
|   |   |-- template.json
|   |   |-- config.json
|   |   |-- planilla30.jpg
|   |-- cartilla100/                # 100 preguntas, 5 opciones (A-E)
|   |   |-- template.json
|   |   |-- config.json
|   |   |-- planilla100.jpg
|   |-- academia100/                # 100 preguntas horizontal APAEC (reemplazado)
|   |   |-- template.json
|   |   |-- config.json
|   |-- academia100v1/              # 100 preguntas + DNI 8 digitos, landscape, ORB
|   |   |-- template.json
|   |   |-- config.json
|   |   |-- plantilla_academia100v1.png
|
|-- uploads/                        # Archivos generados (NO versionado)
|   |-- debug/                      # Imagenes de revision generadas por /api/revisar
|   |-- tools/                      # Salida de herramientas de prueba
|
|-- tools/                          # Herramientas de desarrollo y prueba
|   |-- probar_deteccion.py         # Envia imagen a la API y muestra resultados
|   |-- calibrar_plantilla.py       # Verifica coordenadas del template visualmente
|   |-- medir_academia100v1.py      # Medir coordenadas de burbujas en academia100v1
|   |-- diagnostico_100v1.py        # Diagnostico de deteccion para academia100v1
|
|-- tests/                          # Suite de pruebas pytest (124 tests)
|   |-- conftest.py                 # Fixtures compartidos
|   |-- test_salud.py
|   |-- test_plantillas.py
|   |-- test_detectar.py
|   |-- test_detectar_100.py
|   |-- test_detectar_blanco.py
|   |-- test_calificar.py
|   |-- test_revisar.py
|   |-- test_auth.py
|   |-- test_limpieza.py
|   |-- test_academia100v1.py
|   |-- test_robustez.py            # Calidad de imagen, iluminacion, imagenes degradadas
|
|-- docs/
|   |-- PLAN.md                     # Este archivo
|   |-- PLAN_ROBUSTEZ.md            # Plan de robustez para fotos de celular
|   |-- INTEGRACION.md              # Guia de integracion para desarrolladores
|
|-- api_keys.json                  # API keys (NO versionado, ver example)
|-- api_keys.example.json          # Plantilla de API keys
|
|-- docker/                        # Infraestructura Docker completa
|   |-- Dockerfile                 # Python 3.11 + Gunicorn, usuario no-root
|   |-- docker-compose.yml         # API + nginx reverse proxy
|   |-- DESPLIEGUE.md              # Guia de despliegue y riesgos
|   |-- nginx/
|       |-- conf.d/default.conf    # Rate limiting, proxy, SSL
```

---

## API REST -- Endpoints

**Servidor:** `python main.py` (default `0.0.0.0:8100`)
**Docs interactivos:** `http://localhost:8100/docs`
**Flags:** `--host`, `--port`, `--reload`, `--workers`

### GET /api/salud

Health check. Confirma que el motor esta cargado y cuantas plantillas hay.

**Response 200:**
```json
{"status": "ok", "motor": "cargado", "plantillas_disponibles": 1}
```

### GET /api/plantillas

Lista los modelos de examen disponibles en `plantillas/`.

**Response 200:**
```json
{
  "plantillas": [
    {"nombre": "cartilla30", "num_preguntas": 30, "tiene_config": true}
  ]
}
```

### POST /api/detectar

Recibe imagen, devuelve solo las respuestas detectadas (sin calificar).

**Request:** `multipart/form-data`

| Campo    | Tipo   | Default       | Descripcion                          |
|----------|--------|---------------|--------------------------------------|
| imagen   | file   | (requerido)   | PNG/JPG, max 15 MB                   |
| modelo   | string | "cartilla30"  | Nombre de carpeta en `plantillas/`   |

**Response 200:**
```json
{
  "ok": true,
  "modelo": "cartilla30",
  "num_preguntas": 30,
  "respuestas": [
    {"numero": 1, "detectada": "C"},
    {"numero": 2, "detectada": "A"}
  ],
  "dni": null,
  "imagen_verificada": "<base64 PNG con marcas de deteccion>",
  "calidad_imagen": {"nitidez": 245.3, "brillo_medio": 178.0, "es_aceptable": true, "...": "..."},
  "calidad_alineacion": null
}
```

**Errores:** 400 (imagen vacia/formato), 404 (modelo no existe), 413 (> 15 MB)

### POST /api/calificar

Recibe imagen + clave del cliente. Detecta, compara, califica y devuelve detalle por pregunta.

**Request:** `multipart/form-data`

| Campo              | Tipo   | Default       | Descripcion                              |
|--------------------|--------|---------------|------------------------------------------|
| imagen             | file   | (requerido)   | PNG/JPG, max 15 MB                       |
| modelo             | string | "cartilla30"  | Nombre de carpeta en `plantillas/`       |
| clave              | string | (requerido)   | JSON: `{"1":"B","2":"E","3":"D",...}`     |
| puntos_correcto    | float  | 4.0           | Puntos por respuesta correcta            |
| puntos_incorrecto  | float  | -1.0          | Puntos por respuesta incorrecta          |
| puntaje_posible    | float  | 100.0         | Puntaje maximo para calcular porcentaje  |

**Response 200:**
```json
{
  "ok": true,
  "modelo": "cartilla30",
  "num_preguntas": 30,
  "respuestas": [
    {"numero": 1, "detectada": "C", "correcta": "B", "puntos": -1.0, "marca": "X"},
    {"numero": 2, "detectada": "A", "correcta": "A", "puntos": 4.0, "marca": "C"}
  ],
  "resumen": {
    "correctas": 12,
    "incorrectas": 10,
    "invalidas": 3,
    "sin_respuesta": 5,
    "puntaje": 35.0,
    "puntaje_posible": 100.0,
    "porcentaje": 35.0
  },
  "imagen_verificada": "<base64 PNG>",
  "calidad_imagen": {"nitidez": 245.3, "brillo_medio": 178.0, "es_aceptable": true, "...": "..."},
  "calidad_alineacion": null
}
```

**Errores:** 400 (imagen/formato/clave JSON invalido), 404 (modelo), 413 (tamano)

### POST /api/revisar

Igual que `/api/calificar` pero ademas genera una imagen con circulos de color sobre cada burbuja detectada y la guarda en `uploads/debug/`. La imagen se sirve como archivo estatico.

**Reglas de color:**

| Situacion | Color | Marca |
|-----------|-------|-------|
| 1 letra detectada == correcta | Verde | C |
| 1 letra detectada != correcta | Rojo | X |
| 2+ letras detectadas (multi-marca) | Rojo | I (invalida) |
| Sin respuesta | Sin circulo | - |

**Request:** `multipart/form-data` (mismos campos que `/api/calificar`)

| Campo              | Tipo   | Default       | Descripcion                              |
|--------------------|--------|---------------|------------------------------------------|
| imagen             | file   | (requerido)   | PNG/JPG, max 15 MB                       |
| modelo             | string | "cartilla30"  | Nombre de carpeta en `plantillas/`       |
| clave              | string | (requerido)   | JSON: `{"1":"B","2":"E","3":"D",...}`     |
| puntos_correcto    | float  | 4.0           | Puntos por respuesta correcta            |
| puntos_incorrecto  | float  | -1.0          | Puntos por respuesta incorrecta          |
| puntaje_posible    | float  | 100.0         | Puntaje maximo para calcular porcentaje  |

**Response 200:**
```json
{
  "ok": true,
  "modelo": "cartilla30",
  "num_preguntas": 30,
  "respuestas": [
    {"numero": 1, "detectada": "C", "correcta": "B", "puntos": -1.0, "marca": "X"},
    {"numero": 2, "detectada": "A", "correcta": "A", "puntos": 4.0, "marca": "C"},
    {"numero": 3, "detectada": "AB", "correcta": "A", "puntos": -1.0, "marca": "I"}
  ],
  "resumen": {
    "correctas": 12,
    "incorrectas": 10,
    "invalidas": 3,
    "sin_respuesta": 5,
    "puntaje": 35.0,
    "puntaje_posible": 100.0,
    "porcentaje": 35.0
  },
  "imagen_revision_url": "/uploads/debug/30_20260320_143000.png",
  "ruta_debug": "debug/30_20260320_143000.png",
  "calidad_imagen": {"nitidez": 245.3, "brillo_medio": 178.0, "es_aceptable": true, "...": "..."},
  "calidad_alineacion": null
}
```

La imagen se puede acceder directamente en `http://localhost:8100/uploads/debug/30_20260320_143000.png`.

**Errores:** 400 (imagen/formato/clave JSON invalido), 404 (modelo), 413 (tamano)

### GET /uploads/... (archivos estaticos)

El directorio `uploads/` esta montado como servidor de archivos estaticos. Permite acceder directamente a las imagenes de revision generadas por `/api/revisar` y las salidas de las herramientas de prueba.

---

## Agregar una plantilla nueva

1. Crear carpeta `plantillas/<nombre>/` (ej: `plantillas/cartilla20/`)
2. Agregar `template.json` calibrado con coordenadas exactas de burbujas
3. Opcionalmente agregar `config.json` (preprocesadores: CropPage, etc.)
4. Opcionalmente agregar imagen de referencia para tests
5. La plantilla aparece automaticamente en `GET /api/plantillas`
6. Usarla con `modelo=<nombre>` en `/api/detectar` y `/api/calificar`
7. Agregar tests en `tests/` para validar deteccion con la nueva plantilla

**Plantillas planeadas:**

| Nombre        | Preguntas | Opciones | DNI | Estado       |
|---------------|-----------|----------|-----|------------- |
| cartilla30    | 30        | A-E      | No  | Funcionando  |
| cartilla100   | 100       | A-E      | No  | Funcionando  |
| academia100   | 100       | A-E      | No  | Reemplazado por academia100v1 |
| academia100v1 | 100       | A-E      | Si (8 digitos) | Funcionando (FeatureBasedAlignment + validacion calidad) |
| cartilla20    | 20        | A-E      | No  | Pendiente    |
| cartilla50    | 50        | A-E      | No  | Pendiente    |

---

## Seguridad y validaciones

| Aspecto                | Estado   | Detalle                                                    |
|------------------------|----------|------------------------------------------------------------|
| CORS                   | Hecho    | `allow_origins=["*"]` -- restringir en produccion          |
| Tamano de imagen       | Hecho    | Max 15 MB (`configuracion.py`)                             |
| Formato de imagen      | Hecho    | Solo PNG/JPG/JPEG por extension y MIME                     |
| Errores HTTP           | Hecho    | 400, 404, 413 con mensajes claros en espanol               |
| Sin BD                 | Hecho    | Cero credenciales, cero estado, cero inyeccion SQL         |
| Autenticacion API key  | Hecho    | Header X-API-Key, archivo api_keys.json, middleware en middleware.py |
| Rate limiting          | Hecho    | Contador en memoria por key/dia, headers X-RateLimit-*     |
| HTTPS                  | Listo    | nginx en docker/ con bloque SSL preparado (descomentar)    |
| Calidad de imagen      | Hecho    | Nitidez, brillo, contraste, resolucion validados antes de procesar |
| Calidad de alineacion  | Hecho    | Determinante H, reproyeccion esquinas, ratio de inliers    |

---

## Dependencias

```
opencv-python-headless    # procesamiento de imagen (motor OMR)
numpy                     # operaciones numericas
pandas                    # datos tabulares (motor OMR)
dotmap                    # dicts por atributo (motor OMR)
deepmerge                 # merge de configs (motor OMR)
jsonschema                # validacion JSON de plantillas
matplotlib                # debug visual (motor OMR)
rich                      # logging con formato (motor OMR)
screeninfo                # info pantalla (motor OMR)
fastapi                   # framework API REST
uvicorn                   # servidor ASGI
python-multipart          # upload multipart/form-data
pytest                    # framework de testing
httpx                     # cliente HTTP async (TestClient de FastAPI)
```

---

## Reglas de codigo

- `main.py` fino: solo levanta uvicorn, nada de logica
- Toda logica propia en `zipdetector/`
- Motor OMR en `src/` (vendorizado, no modificar salvo bugs criticos)
- API sin estado, sin BD, sin filesystem persistente
- Un archivo, una responsabilidad
- Sin emojis en codigo ni documentacion
- `plantillas/` versionado en git
- Tests en `tests/` con pytest

---

## Progreso

### Completado

- [x] Motor OMR autocontenido vendorizado desde OMRChecker en `src/`
- [x] Plantilla `cartilla30` calibrada (30 preguntas, 5 opciones A-E, deteccion verificada)
- [x] Plantilla `cartilla100` calibrada (100 preguntas, 5 opciones A-E, 4 columnas)
- [x] Plantilla `academia100v1` calibrada (100 preguntas + DNI 8 digitos, landscape, FeatureBasedAlignment)
- [x] Entry point `main.py` con uvicorn y flags `--host/--port/--reload/--workers`
- [x] `GET /api/salud` -- health check con conteo de plantillas
- [x] `GET /api/plantillas` -- listado dinamico de modelos disponibles
- [x] `POST /api/detectar` -- deteccion de respuestas, retorno JSON + imagen base64 + calidad
- [x] `POST /api/calificar` -- deteccion + calificacion con clave del cliente + calidad
- [x] `POST /api/revisar` -- calificacion + imagen verde/rojo + calidad + historial en uploads/debug/
- [x] Imagen verificada codificada en base64 incluida en respuestas
- [x] Imagen de revision con circulos verde (correcta) / rojo (incorrecta/invalida)
- [x] Deteccion de multi-marca (2+ letras en una pregunta = invalida, marca "I")
- [x] Directorio `uploads/` montado como archivos estaticos
- [x] CORS middleware habilitado
- [x] Validacion de imagen: tamano (15 MB), formato (PNG/JPG), contenido no vacio
- [x] Errores HTTP estructurados (400, 404, 413) con mensajes claros
- [x] Esquemas Pydantic para todos los request/response
- [x] Herramienta `probar_deteccion.py` con modo deteccion y modo revision (`--revisar`)
- [x] Herramienta `calibrar_plantilla.py` para verificacion visual de coordenadas
- [x] Suite de tests con pytest y httpx (TestClient) -- 124 tests
- [x] Thread pool (run_in_threadpool) para no bloquear el event loop
- [x] Soporte multi-worker via --workers en main.py
- [x] Autenticacion con API key (X-API-Key, archivo api_keys.json)
- [x] Rate limiting por key con contador diario en memoria
- [x] Logging estructurado con request_id a logs/api.log
- [x] Limpieza automatica de uploads/debug/ (14 dias retencion)
- [x] Parametro incluir_imagen para omitir base64 en respuestas
- [x] Parametro preprocesar para activar CropPage (fotos de celular)
- [x] Dockerfile + docker-compose.yml para despliegue
- [x] Infraestructura Docker en carpeta docker/ con nginx reverse proxy
- [x] Rate limiting por IP en nginx (resuelve el problema multi-worker)
- [x] HTTPS preparado en nginx (bloque SSL listo para descomentar)
- [x] Health checks en Docker
- [x] Contenedor ejecuta como usuario no-root
- [x] Limites de memoria y CPU en docker-compose
- [x] Gunicorn max-requests para evitar fugas de memoria
- [x] Archivos estaticos servidos por nginx (no por la API)
- [x] Validacion de calidad de imagen (nitidez, brillo, contraste, resolucion) en `src/validators/quality.py`
- [x] Correccion de iluminacion (shadow removal) en `src/processors/IlluminationCorrection.py`
- [x] Validacion post-alineacion: determinante de H, reproyeccion de esquinas, ratio de inliers
- [x] Lowe ratio test y min_matches en FeatureBasedAlignment
- [x] Feedback de calidad en API: `calidad_imagen` y `calidad_alineacion` en todos los endpoints POST
- [x] Tests de robustez (20 tests): calidad, iluminacion, pipeline, imagenes degradadas
- [x] Deteccion de DNI en plantillas academia (8 digitos, grid vertical 0-9)

### Pendiente

- [ ] Crear plantilla `cartilla20` (20 preguntas, calibrar coordenadas)
- [ ] Crear plantilla `cartilla50` (50 preguntas, calibrar coordenadas)
- [ ] Correccion de rotacion (Deskew) para fotos con angulo
- [ ] Correccion de perspectiva trapezoidal
- [ ] Score de confianza por pregunta
- [ ] Threshold adaptativo por zona
- [ ] Endpoint `/api/validar-imagen` (pre-validacion rapida)
- [ ] Reemplazar motor `src/` con logica propia mas ligera
- [ ] CI/CD: ejecutar tests automaticamente en push

---

## Notas tecnicas

### Como funciona la deteccion internamente

1. Cliente sube imagen via multipart
2. `app.py` valida formato/tamano, localiza el workspace de la plantilla
3. Imagen se guarda en archivo temporal
4. `src/single_image.detect_answers_from_image()` procesa la imagen:
   a. Carga `template.json` con coordenadas de burbujas
   b. **Valida calidad de imagen** (nitidez, brillo, contraste, resolucion)
   c. Si la calidad no es aceptable, retorna error con `calidad_imagen`
   d. Aplica preprocesadores de `config.json` (IlluminationCorrection, FeatureBasedAlignment, etc.)
   e. **Extrae calidad de alineacion** (matches, inliers, calidad de homografia)
   f. Lee la intensidad de cada burbuja y determina la marcada
   g. Genera imagen con marcas de verificacion (CheckedOMRs)
5. Se extrae la imagen verificada y se codifica en base64
6. Se estructura el resultado en Pydantic con `calidad_imagen` y `calidad_alineacion`
7. Archivos temporales se eliminan

### Calibracion de plantillas

Cada plantilla necesita un `template.json` con coordenadas pixeladas exactas respecto a la imagen de referencia. El proceso de calibracion implica:
- Analizar la imagen de la cartilla a resolucion nativa
- Medir `origin` (esquina superior-izquierda de la primera burbuja)
- Medir `bubblesGap` (distancia horizontal entre opciones)
- Medir `labelsGap` (distancia vertical entre preguntas)
- Medir `bubbleDimensions` (ancho x alto de cada burbuja)
- Validar con la imagen de referencia hasta obtener 100% de deteccion
