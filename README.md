# ZipgradeDetectorIA

Servicio API REST para deteccion automatica de respuestas en cartillas OMR (Optical Mark Recognition).
Recibe imagen, devuelve JSON con respuestas detectadas. Sin dependencia de base de datos.

Incluye validacion de calidad de imagen, correccion de iluminacion y feedback de alineacion
para fotos tomadas desde celular en entorno web.

---

## Requisitos

- Python 3.12+ (probado con 3.12.5)
- Windows 10/11 (para la herramienta de seleccion de archivo)

## Instalacion

```powershell
cd C:\ruta\a\ZIPEXTRACTOR

# Crear entorno virtual (solo la primera vez)
python -m venv venv

# Instalar dependencias
.\venv\Scripts\pip.exe install -r requirements.txt
```

---

## Comandos

### Iniciar la API

```powershell
.\venv\Scripts\python.exe main.py
```

Con opciones:

```powershell
.\venv\Scripts\python.exe main.py --port 8100 --reload
```

| Flag       | Default     | Descripcion                              |
|------------|-------------|------------------------------------------|
| --host     | 0.0.0.0     | Host donde escucha el servidor           |
| --port     | 8100        | Puerto del servidor                      |
| --workers  | 1           | Workers paralelos (produccion: 4)        |
| --reload   | off         | Auto-recarga al editar codigo (desarrollo)|

Para produccion con multiples workers:

```powershell
.\venv\Scripts\python.exe main.py --workers 4
```

Una vez arrancado:
- API: `http://localhost:8100`
- Docs interactivos (Swagger): `http://localhost:8100/docs`

---

### Probar deteccion

Requiere que la API este corriendo en otra terminal.

```powershell
# Dialogo de seleccion de archivo (auto-detecta el modelo)
.\venv\Scripts\python.exe tools\probar_deteccion.py

# Con ruta directa (auto-detecta modelo por nombre de archivo)
.\venv\Scripts\python.exe tools\probar_deteccion.py "plantillas\cartilla30\planilla30.jpg"

# Con ruta + modelo explicito
.\venv\Scripts\python.exe tools\probar_deteccion.py "C:\ruta\a\cartilla.png" cartilla100
```

El resultado muestra la tabla de respuestas en consola y abre una imagen con las respuestas detectadas pintadas en verde.

---

### Probar revision (con clave ficticia)

Requiere que la API este corriendo. Llama a `/api/revisar` con una clave aleatoria para visualizar el resultado completo con imagen verde/rojo.

```powershell
# Revision con clave ficticia
.\venv\Scripts\python.exe tools\probar_deteccion.py "plantillas\cartilla30\planilla30.jpg" --revisar

# Con modelo explicito
.\venv\Scripts\python.exe tools\probar_deteccion.py "mi_imagen.jpg" cartilla100 --revisar
```

Muestra una tabla Detectada/Correcta/Resultado en consola y la URL de la imagen de revision generada.

---

### Calibrar plantilla

Genera una imagen de verificacion visual que superpone la rejilla del template sobre la imagen real de la cartilla.

```powershell
# Verificar alineacion de cartilla30
.\venv\Scripts\python.exe tools\calibrar_plantilla.py plantillas\cartilla30

# Verificar alineacion de cartilla100
.\venv\Scripts\python.exe tools\calibrar_plantilla.py plantillas\cartilla100

# Verificar alineacion de academia100v1
.\venv\Scripts\python.exe tools\calibrar_plantilla.py plantillas\academia100v1
```

Genera `calibracion_visual.png` dentro de la carpeta de la plantilla.

---

### Ejecutar tests

```powershell
# Suite completa (124 tests)
.\venv\Scripts\python.exe -m pytest tests/ -v

# Solo tests de un archivo
.\venv\Scripts\python.exe -m pytest tests\test_detectar.py -v
.\venv\Scripts\python.exe -m pytest tests\test_detectar_100.py -v
.\venv\Scripts\python.exe -m pytest tests\test_detectar_blanco.py -v
.\venv\Scripts\python.exe -m pytest tests\test_calificar.py -v
.\venv\Scripts\python.exe -m pytest tests\test_revisar.py -v
.\venv\Scripts\python.exe -m pytest tests\test_plantillas.py -v
.\venv\Scripts\python.exe -m pytest tests\test_auth.py -v
.\venv\Scripts\python.exe -m pytest tests\test_limpieza.py -v
.\venv\Scripts\python.exe -m pytest tests\test_salud.py -v
.\venv\Scripts\python.exe -m pytest tests\test_academia100v1.py -v
.\venv\Scripts\python.exe -m pytest tests\test_robustez.py -v

# Un test especifico
.\venv\Scripts\python.exe -m pytest tests\test_detectar.py::TestDetectarExito::test_deteccion_ok -v
```

| Archivo                   | Que prueba                                              |
|---------------------------|---------------------------------------------------------|
| test_salud.py             | Health check de la API                                  |
| test_plantillas.py        | Listado de plantillas disponibles                       |
| test_detectar.py          | Deteccion OMR con cartilla30                            |
| test_detectar_100.py      | Deteccion OMR con cartilla100                           |
| test_detectar_blanco.py   | Plantillas en blanco no producen falsos positivos       |
| test_calificar.py         | Calificacion con clave de respuestas                    |
| test_revisar.py           | Revision con imagen verde/rojo generada                 |
| test_auth.py              | Autenticacion API key y rate limiting                   |
| test_limpieza.py          | Limpieza automatica de archivos debug antiguos          |
| test_academia100v1.py     | Deteccion OMR con academia100v1 (100 preguntas + DNI)   |
| test_robustez.py          | Validacion de calidad, iluminacion e imagenes degradadas|

---

## Endpoints de la API

| Metodo | Ruta             | Descripcion                                              |
|--------|------------------|----------------------------------------------------------|
| GET    | /api/salud       | Health check del servicio                                |
| GET    | /api/plantillas  | Lista modelos de examen disponibles                      |
| POST   | /api/detectar    | Envia imagen, recibe respuestas detectadas + calidad     |
| POST   | /api/calificar   | Envia imagen + clave, recibe calificacion JSON + calidad |
| POST   | /api/revisar     | Calificacion + imagen verde/rojo + calidad               |
| GET    | /uploads/...     | Archivos estaticos (imagenes de revision y herramientas) |

Todos los endpoints POST devuelven informacion de calidad de imagen (`calidad_imagen`) y
calidad de alineacion (`calidad_alineacion`) cuando estan disponibles.

Ver documentacion completa con ejemplos en `http://localhost:8100/docs`.

Para integrar esta API en tu sistema (PHP, JavaScript, Python, etc.), consultar [`docs/INTEGRACION.md`](docs/INTEGRACION.md).

---

## Plantillas disponibles

| Modelo        | Preguntas | Columnas | DNI | Imagen referencia              |
|---------------|-----------|----------|-----|--------------------------------|
| cartilla30    | 30        | 2        | No  | plantillas/cartilla30/         |
| cartilla100   | 100       | 4        | No  | plantillas/cartilla100/        |
| academia100   | 100       | 4        | No  | plantillas/academia100/        |
| academia100v1 | 100       | 4        | Si  | plantillas/academia100v1/ (APAEC, landscape, FeatureBasedAlignment + DNI 8 digitos) |

---

## Estructura del proyecto

```
ZIPEXTRACTOR/
|-- main.py                     # Punto de entrada (--workers, --reload)
|-- requirements.txt            # Dependencias Python
|-- api_keys.example.json       # Plantilla de API keys
|
|-- docker/                     # Infraestructura Docker
|   |-- Dockerfile              # Imagen Python 3.11 + Gunicorn (usuario no-root)
|   |-- docker-compose.yml      # API + nginx reverse proxy
|   |-- DESPLIEGUE.md           # Guia de despliegue y riesgos
|   |-- nginx/
|       |-- conf.d/default.conf # Rate limiting, proxy, SSL
|       |-- ssl/                # Certificados (no versionado)
|
|-- plantillas/                 # Modelos de examen calibrados
|   |-- cartilla30/             # 30 preguntas (2 columnas x 15 filas)
|   |-- cartilla100/            # 100 preguntas (4 columnas x 25 filas)
|   |-- academia100/            # 100 preguntas horizontal APAEC
|   |-- academia100v1/          # 100 preguntas + DNI (landscape, FeatureBasedAlignment)
|
|-- src/                        # Motor OMR (vendorizado desde OMRChecker)
|   |-- single_image.py         # detect_answers_from_image() + validacion de calidad
|   |-- core.py                 # Lectura de burbujas y deteccion de gaps
|   |-- template.py             # Modelo de plantilla
|   |-- validators/             # Validacion de calidad de imagen
|   |   |-- quality.py          # Nitidez, brillo, contraste, resolucion
|   |-- processors/             # Preprocesadores de imagen
|   |   |-- FeatureBasedAlignment.py  # Alineacion ORB + validacion de homografia
|   |   |-- IlluminationCorrection.py # Correccion de sombras e iluminacion
|   |   |-- CropOnMarkers.py    # Recorte por marcadores fiduciales
|   |   |-- CropPage.py         # Recorte de pagina
|   |-- schemas/                # Validacion JSON de plantillas
|   |-- utils/                  # Utilidades del motor
|
|-- zipdetector/                # Logica propia del servicio
|   |-- configuracion.py        # Rutas, limites, retencion
|   |-- api/
|       |-- app.py              # FastAPI: endpoints + lifespan
|       |-- modelos.py          # Esquemas Pydantic (incluye CalidadImagenResponse)
|       |-- imagen_revision.py  # Imagen verde/rojo + limpieza
|       |-- middleware.py        # Auth, rate limiting, logging
|
|-- tests/                      # Suite de pruebas (124 tests)
|-- tools/                      # Herramientas de desarrollo y diagnostico
|-- docs/
|   |-- PLAN.md                 # Plan de desarrollo interno
|   |-- PLAN_ROBUSTEZ.md        # Plan de robustez para fotos de celular
|   |-- INTEGRACION.md          # Guia de integracion para desarrolladores
|
|-- uploads/                    # Archivos generados (NO versionado)
|   |-- debug/                  # Imagenes de revision (limpieza auto 14 dias)
|   |-- tools/                  # Salida de herramientas de prueba
|
|-- logs/                       # Logs de la API (api.log)
```

---

## Agregar una plantilla nueva

1. Crear carpeta `plantillas/<nombre>/`
2. Agregar la imagen de referencia (JPG o PNG de la cartilla en blanco)
3. Calibrar coordenadas: ejecutar el script de calibracion o medir manualmente
4. Crear `template.json` con origin, bubblesGap, labelsGap calibrados
5. Opcionalmente agregar `config.json`
6. Verificar con `tools\calibrar_plantilla.py plantillas\<nombre>`
7. Aparece automaticamente en `GET /api/plantillas`
8. Usarla con `modelo=<nombre>` en los endpoints

Ver `plantillas/README.md` para la guia completa de calibracion.

---

## Autenticacion (API keys)

La API soporta autenticacion opcional con API keys. Si el archivo `api_keys.json` existe en la raiz del proyecto, la autenticacion se activa automaticamente.

1. Copiar el ejemplo:

```powershell
copy api_keys.example.json api_keys.json
```

2. Editar `api_keys.json` con las keys reales:

```json
{
  "mi-key-secreta": {
    "nombre": "Mi Sistema",
    "limite_diario": 0,
    "activa": true
  },
  "colegio-cliente": {
    "nombre": "Colegio San Jose",
    "limite_diario": 500,
    "activa": true
  }
}
```

- `limite_diario: 0` = sin limite (para tu sistema propio)
- Enviar el header `X-API-Key` en cada request
- Sin `api_keys.json`, la API funciona sin autenticacion (modo desarrollo)

### Auditoria de uso por API key

La API registra cada request en `logs/api.log` con:

- metodo y ruta
- status code
- duracion en ms
- `key=<nombre>` (campo `nombre` de `api_keys.json`)
- `rid=<request_id>` para trazabilidad

Ejemplo de lectura de logs en Linux:

```bash
tail -f logs/api.log
```

Ejemplo en PowerShell:

```powershell
Get-Content .\logs\api.log -Wait
```

Con esto puedes saber exactamente que plan/cliente (Personal, Gratis, Pro, Pro+) consumio cada request.

---

## Docker

La infraestructura Docker esta en la carpeta `docker/` e incluye la API con Gunicorn y nginx como reverse proxy con rate limiting por IP, headers de seguridad y soporte para HTTPS.

Notas de rendimiento:

- El numero de workers es configurable con `GUNICORN_WORKERS`.
- En el `docker compose` local se recomienda usar `GUNICORN_WORKERS=2`.
- Para hosting compartido tipo Banahosting **no** se recomienda subir workers; alli la estrategia correcta es limitar concurrencia con `OMR_MAX_CONCURRENT=1`.

```powershell
# Configurar API keys
copy api_keys.example.json api_keys.json

# Construir y levantar
cd docker
docker compose up -d --build

# Ver logs
docker compose logs -f

# Verificar
curl http://localhost:8100/api/salud

# Detener
docker compose down
```

Para la guia completa de despliegue, riesgos y soluciones, consultar [`docker/DESPLIEGUE.md`](docker/DESPLIEGUE.md).

Para despliegue en hosting compartido cPanel/Python App (Banahosting), consultar [`docs/BANAHOSTING_PYTHON_APP.md`](docs/BANAHOSTING_PYTHON_APP.md).

Si en cPanel aparece `metadata-generation-failed` al instalar dependencias, usar el perfil [`requirements-hosting.txt`](requirements-hosting.txt) con wheels binarios:

```bash
pip install --upgrade pip setuptools wheel
pip install --only-binary=:all: -r requirements-hosting.txt
```

### Nota de modo de despliegue

- En Banahosting compartido (cPanel Python App), la API se ejecuta con Passenger + venv, sin Docker.
- En ese escenario, agregar en cPanel estas variables de entorno:
  - `OMR_MAX_CONCURRENT=1`
  - `OMR_COOLDOWN_SECONDS=0.5`
  - `OPENCV_NUM_THREADS=1`
- Si el hosting no permite usar directivas Passenger en `.htaccess`, estas variables siguen ayudando a evitar el 100% de CPU y el exceso de procesos.
- El stack Docker (`zipdetector2026`) aplica para VPS/servidores con Docker disponible.

---

## Licencia

Este proyecto usa licencia Apache 2.0.

- Licencia del codigo: [`LICENSE`](LICENSE)
- Politica de uso de API keys: [`docs/LICENCIA_API_KEYS.md`](docs/LICENCIA_API_KEYS.md)
