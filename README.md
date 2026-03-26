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
| --reload   | off         | Auto-recarga al editar codigo (desarrollo)|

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

---

## Estructura del proyecto

```
ZipgradeDetectorIA/
|-- main.py                     # Punto de entrada (levanta la API)
|-- requirements.txt            # Dependencias Python
|-- README.md
|
|-- plantillas/                 # Modelos de examen calibrados
|   |-- cartilla30/             # 30 preguntas (2 columnas x 15 filas)
|   |-- cartilla100/            # 100 preguntas (4 columnas x 25 filas)
|
|-- uploads/                    # Archivos generados (NO versionado)
|   |-- debug/                  # Imagenes de revision de /api/revisar
|   |-- tools/                  # Salida de herramientas de prueba
|
|-- zipdetector/                # Logica propia del servicio
|   |-- configuracion.py        # Rutas y ajustes globales
|   |-- api/
|       |-- app.py              # FastAPI: 5 endpoints + StaticFiles
|       |-- modelos.py          # Esquemas Pydantic
|       |-- imagen_revision.py  # Generacion de imagen verde/rojo
|
|-- src/                        # Motor OMR (basado en OMRChecker)
|-- tests/                      # Suite de pruebas pytest
|-- tools/                      # Herramientas de desarrollo
|   |-- probar_deteccion.py     # Prueba interactiva (deteccion + revision)
|   |-- calibrar_plantilla.py   # Verificacion visual de coordenadas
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
