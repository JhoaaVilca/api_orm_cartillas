# ZipgradeDetectorIA

Servicio API REST para deteccion automatica de respuestas en cartillas OMR.
Recibe imagen, devuelve JSON con respuestas detectadas. Sin dependencia de base de datos.

---

## Requisitos

- Python 3.11+
- Windows 10/11 (para la herramienta de seleccion de archivo)

## Instalacion

```powershell
cd D:\PROGRAMAS\Xampp\htdocs\ZipgradeDetectorIA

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
```

Genera `calibracion_visual.png` dentro de la carpeta de la plantilla.

---

### Ejecutar tests

```powershell
# Suite completa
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

# Un test especifico
.\venv\Scripts\python.exe -m pytest tests\test_detectar.py::TestDetectarExito::test_deteccion_ok -v
```

| Archivo                   | Que prueba                                              |
|---------------------------|---------------------------------------------------------|
| test_salud.py             | Health check de la API                                  |
| test_plantillas.py        | Listado de plantillas (cartilla30 y cartilla100)        |
| test_detectar.py          | Deteccion OMR con cartilla30                            |
| test_detectar_100.py      | Deteccion OMR con cartilla100                           |
| test_detectar_blanco.py   | Plantillas en blanco no producen falsos positivos       |
| test_calificar.py         | Calificacion con clave de respuestas                    |
| test_revisar.py           | Revision con imagen verde/rojo generada                 |
| test_auth.py              | Autenticacion API key y rate limiting                   |
| test_limpieza.py          | Limpieza automatica de archivos debug antiguos          |

---

## Endpoints de la API

| Metodo | Ruta             | Descripcion                                              |
|--------|------------------|----------------------------------------------------------|
| GET    | /api/salud       | Health check del servicio                                |
| GET    | /api/plantillas  | Lista modelos de examen disponibles                      |
| POST   | /api/detectar    | Envia imagen, recibe respuestas detectadas               |
| POST   | /api/calificar   | Envia imagen + clave, recibe calificacion JSON           |
| POST   | /api/revisar     | Calificacion + imagen verde/rojo guardada en uploads/    |
| GET    | /uploads/...     | Archivos estaticos (imagenes de revision y herramientas) |

Ver documentacion completa con ejemplos en `http://localhost:8100/docs`.

Para integrar esta API en tu sistema (PHP, JavaScript, Python, etc.), consultar [`docs/INTEGRACION.md`](docs/INTEGRACION.md).

---

## Plantillas disponibles

| Modelo      | Preguntas | Columnas | Imagen referencia         |
|-------------|-----------|----------|---------------------------|
| cartilla30  | 30        | 2        | plantillas/cartilla30/    |
| cartilla100 | 100       | 4        | plantillas/cartilla100/   |
| academia100 | 100     | 4        | plantillas/academia100/ (APAEC; template acorde a academia100.jpg) |

---

## Estructura del proyecto

```
ZipgradeDetectorIA/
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
|
|-- uploads/                    # Archivos generados (NO versionado)
|   |-- debug/                  # Imagenes de revision (limpieza auto 14 dias)
|   |-- tools/                  # Salida de herramientas de prueba
|
|-- zipdetector/                # Logica propia del servicio
|   |-- configuracion.py        # Rutas, limites, retencion
|   |-- api/
|       |-- app.py              # FastAPI: endpoints + lifespan
|       |-- modelos.py          # Esquemas Pydantic
|       |-- imagen_revision.py  # Imagen verde/rojo + limpieza
|       |-- middleware.py        # Auth, rate limiting, logging
|
|-- src/                        # Motor OMR (basado en OMRChecker)
|-- tests/                      # Suite de pruebas (68 tests)
|-- tools/                      # Herramientas de desarrollo
|-- docs/
|   |-- PLAN.md                 # Plan de desarrollo interno
|   |-- INTEGRACION.md          # Guia de integracion para desarrolladores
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

---

## Docker

La infraestructura Docker esta en la carpeta `docker/` e incluye la API con Gunicorn (4 workers) y nginx como reverse proxy con rate limiting por IP, headers de seguridad y soporte para HTTPS.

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
