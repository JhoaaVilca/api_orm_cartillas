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

### Probar deteccion (herramienta CLI)

Requiere que la API este corriendo en otra terminal.

**Con dialogo de seleccion de archivo:**

```powershell
.\venv\Scripts\python.exe tools\probar_deteccion.py
```

**Con ruta directa:**

```powershell
.\venv\Scripts\python.exe tools\probar_deteccion.py "C:\ruta\a\cartilla.png"
```

**Con ruta + modelo especifico:**

```powershell
.\venv\Scripts\python.exe tools\probar_deteccion.py "C:\ruta\a\cartilla.png" cartilla30
```

---

### Ejecutar tests

```powershell
.\venv\Scripts\python.exe -m pytest tests/ -v
```

Solo un archivo:

```powershell
.\venv\Scripts\python.exe -m pytest tests\test_detectar.py -v
```

Solo un test especifico:

```powershell
.\venv\Scripts\python.exe -m pytest tests\test_detectar.py::TestDetectarExito::test_deteccion_ok -v
```

---

## Endpoints de la API

| Metodo | Ruta             | Descripcion                                    |
|--------|------------------|------------------------------------------------|
| GET    | /api/salud       | Health check del servicio                      |
| GET    | /api/plantillas  | Lista modelos de examen disponibles            |
| POST   | /api/detectar    | Envia imagen, recibe respuestas detectadas     |
| POST   | /api/calificar   | Envia imagen + clave, recibe calificacion      |

Ver documentacion completa con ejemplos en `http://localhost:8100/docs` o en `docs/PLAN.md`.

---

## Estructura del proyecto

```
ZipgradeDetectorIA/
|-- main.py              # Punto de entrada (levanta la API)
|-- requirements.txt     # Dependencias Python
|-- README.md            # Este archivo
|
|-- plantillas/          # Modelos de examen calibrados
|   |-- cartilla30/      # 30 preguntas, opciones A-E
|
|-- zipdetector/         # Logica propia del servicio
|   |-- configuracion.py
|   |-- api/
|       |-- app.py       # FastAPI: endpoints + logica
|       |-- modelos.py   # Esquemas Pydantic
|
|-- src/                 # Motor OMR vendorizado (no modificar)
|-- tests/               # Suite de pruebas pytest
|-- tools/               # Herramientas de desarrollo
|-- docs/                # Documentacion extendida
```

---

## Agregar una plantilla nueva

1. Crear carpeta `plantillas/<nombre>/`
2. Agregar `template.json` calibrado
3. Opcionalmente agregar `config.json`
4. Aparece automaticamente en `GET /api/plantillas`
5. Usarla con `modelo=<nombre>` en los endpoints
