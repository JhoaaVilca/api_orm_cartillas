# Guia de Integracion -- ZipgradeDetectorIA API

Guia para desarrolladores que deseen integrar el servicio de deteccion y calificacion OMR en sus sistemas.

---

## Informacion general

| Aspecto | Detalle |
|---------|---------|
| Protocolo | HTTP REST |
| Formato de entrada | `multipart/form-data` |
| Formato de salida | JSON |
| Autenticacion | API key via header `X-API-Key` (opcional, se activa con `api_keys.json`) |
| Base URL por defecto | `http://localhost:8100` |
| Docs interactivos | `http://localhost:8100/docs` (Swagger UI) |
| Tamano maximo de imagen | 25 MB |
| Formatos de imagen | PNG, JPG, JPEG |
| Estado del servicio | Stateless -- no almacena datos entre requests |
| Calidad de imagen | Todos los endpoints POST retornan `calidad_imagen` y `calidad_alineacion` |
| Modelos disponibles | cartilla30, cartilla100, academia100, academia100v1 |

---

## Flujo tipico de integracion

```
Sistema del cliente                          ZipgradeDetectorIA API
        |                                              |
        |  1. Verificar que el servicio esta vivo      |
        |  GET /api/salud                              |
        |--------------------------------------------->|
        |<---------------------------------------------|
        |  {"status":"ok", "plantillas_disponibles":2} |
        |                                              |
        |  2. Consultar modelos disponibles             |
        |  GET /api/plantillas                         |
        |--------------------------------------------->|
        |<---------------------------------------------|
        |  {"plantillas":[{"nombre":"cartilla30",...}]} |
        |                                              |
        |  3a. Solo detectar (sin calificar)           |
        |  POST /api/detectar  (imagen + modelo)       |
        |--------------------------------------------->|
        |<---------------------------------------------|
        |  {"ok":true, "respuestas":[...]}             |
        |                                              |
        |  3b. Detectar y calificar                    |
        |  POST /api/calificar (imagen + modelo + clave)|
        |--------------------------------------------->|
        |<---------------------------------------------|
        |  {"ok":true, "respuestas":[...], "resumen":{}|
        |                                              |
        |  3c. Detectar, calificar y generar imagen    |
        |  POST /api/revisar (imagen + modelo + clave) |
        |--------------------------------------------->|
        |<---------------------------------------------|
        |  {"ok":true, ..., "imagen_revision_url":"..."} |
        |                                              |
        |  4. Descargar imagen de revision (opcional)  |
        |  GET /uploads/debug/30_20260325_143000.png   |
        |--------------------------------------------->|
        |<---------------------------------------------|
        |  (archivo PNG)                               |
```

---

## Endpoints

### GET /api/salud

Verifica que el servicio esta operativo. Usarlo como health check antes de enviar trabajo.

**Ejemplo con curl:**

```bash
curl http://localhost:8100/api/salud
```

**Respuesta:**

```json
{"status": "ok", "motor": "cargado", "plantillas_disponibles": 2}
```

---

### GET /api/plantillas

Lista los modelos de examen disponibles. Permite al cliente saber que valores puede usar en el campo `modelo`.

```bash
curl http://localhost:8100/api/plantillas
```

```json
{
  "plantillas": [
    {"nombre": "cartilla30", "num_preguntas": 30, "tiene_config": true},
    {"nombre": "cartilla100", "num_preguntas": 100, "tiene_config": true}
  ]
}
```

---

### POST /api/detectar

Envia una imagen escaneada de la cartilla y recibe las respuestas detectadas. No requiere clave de respuestas.

**Campos del formulario (multipart/form-data):**

| Campo  | Tipo   | Requerido | Default      | Descripcion |
|--------|--------|-----------|--------------|-------------|
| imagen | file   | Si        | -            | Imagen PNG o JPG de la cartilla (max 25 MB) |
| modelo | string | No        | "cartilla30" | Nombre del modelo de examen |

**Ejemplo con curl:**

```bash
curl -X POST http://localhost:8100/api/detectar \
  -F "imagen=@cartilla_escaneada.jpg" \
  -F "modelo=cartilla30"
```

**Ejemplo con JavaScript (fetch):**

```javascript
const formData = new FormData();
formData.append('imagen', archivoImagen);
formData.append('modelo', 'cartilla30');

const resp = await fetch('http://localhost:8100/api/detectar', {
  method: 'POST',
  body: formData,
});
const data = await resp.json();

if (data.ok) {
  console.log(`Detectadas ${data.num_preguntas} preguntas`);
  for (const r of data.respuestas) {
    console.log(`Pregunta ${r.numero}: ${r.detectada || '(vacia)'}`);
  }
}
```

**Ejemplo con PHP:**

```php
$ch = curl_init('http://localhost:8100/api/detectar');
curl_setopt($ch, CURLOPT_POST, true);
curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
curl_setopt($ch, CURLOPT_POSTFIELDS, [
    'imagen' => new CURLFile('/ruta/a/cartilla.jpg', 'image/jpeg', 'cartilla.jpg'),
    'modelo' => 'cartilla30',
]);
$response = curl_exec($ch);
$data = json_decode($response, true);

if ($data['ok']) {
    foreach ($data['respuestas'] as $r) {
        echo "Pregunta {$r['numero']}: {$r['detectada']}\n";
    }
}
```

**Ejemplo con Python (requests):**

```python
import requests

with open("cartilla.jpg", "rb") as f:
    resp = requests.post(
        "http://localhost:8100/api/detectar",
        files={"imagen": ("cartilla.jpg", f, "image/jpeg")},
        data={"modelo": "cartilla30"},
    )

data = resp.json()
if data["ok"]:
    for r in data["respuestas"]:
        print(f"Pregunta {r['numero']}: {r['detectada'] or '(vacia)'}")
```

**Respuesta exitosa:**

```json
{
  "ok": true,
  "modelo": "cartilla30",
  "num_preguntas": 30,
  "respuestas": [
    {"numero": 1, "detectada": "C", "correcta": null, "puntos": null, "marca": null},
    {"numero": 2, "detectada": "A", "correcta": null, "puntos": null, "marca": null},
    {"numero": 3, "detectada": "",  "correcta": null, "puntos": null, "marca": null}
  ],
  "dni": null,
  "imagen_verificada": "iVBORw0KGgo...",
  "calidad_imagen": {
    "nitidez": 245.3,
    "brillo_medio": 178.0,
    "contraste": 67.2,
    "resolucion_min": 1200,
    "ancho": 2804,
    "alto": 2336,
    "es_aceptable": true,
    "advertencias": [],
    "error_bloqueante": null
  },
  "calidad_alineacion": {
    "total_matches": 156,
    "inliers": 98,
    "calidad": "BUENA"
  }
}
```

| Campo | Descripcion |
|-------|-------------|
| `ok` | `true` si la deteccion fue exitosa |
| `respuestas[].numero` | Numero de pregunta (1-based) |
| `respuestas[].detectada` | Letra detectada ("A"-"E"), vacia si no se marco, o multiples letras si hay multi-marca |
| `dni` | DNI detectado (solo en plantillas academia con grid de digitos, null si no aplica) |
| `imagen_verificada` | Imagen base64 (PNG/JPG) con marcas del motor OMR superpuestas |
| `calidad_imagen` | Metricas de calidad: nitidez, brillo, contraste, resolucion, advertencias |
| `calidad_imagen.es_aceptable` | `false` si la imagen fue rechazada por calidad insuficiente |
| `calidad_imagen.advertencias` | Lista de advertencias (imagen oscura, baja resolucion, etc.) |
| `calidad_imagen.error_bloqueante` | Mensaje de error si la imagen fue rechazada |
| `calidad_alineacion` | Calidad de la alineacion ORB (null si la plantilla no usa FeatureBasedAlignment) |

---

### POST /api/calificar

Detecta respuestas y las compara contra una clave proporcionada por el cliente. Retorna el detalle por pregunta y un resumen con puntaje.

**Campos adicionales respecto a /api/detectar:**

| Campo             | Tipo   | Requerido | Default | Descripcion |
|-------------------|--------|-----------|---------|-------------|
| clave             | string | Si        | -       | JSON con respuestas correctas: `{"1":"B","2":"E","3":"D",...}` |
| puntos_correcto   | float  | No        | 4.0     | Puntos otorgados por respuesta correcta |
| puntos_incorrecto | float  | No        | -1.0    | Puntos otorgados por respuesta incorrecta o invalida |
| puntaje_posible   | float  | No        | 100.0   | Puntaje maximo para calcular porcentaje |

**Ejemplo con curl:**

```bash
curl -X POST http://localhost:8100/api/calificar \
  -F "imagen=@cartilla.jpg" \
  -F "modelo=cartilla30" \
  -F 'clave={"1":"B","2":"A","3":"C","4":"D","5":"E","6":"A","7":"B","8":"C","9":"D","10":"E","11":"A","12":"B","13":"C","14":"D","15":"E","16":"A","17":"B","18":"C","19":"D","20":"E","21":"A","22":"B","23":"C","24":"D","25":"E","26":"A","27":"B","28":"C","29":"D","30":"E"}' \
  -F "puntos_correcto=4" \
  -F "puntos_incorrecto=-1" \
  -F "puntaje_posible=120"
```

**Ejemplo con JavaScript:**

```javascript
const clave = {};
for (let i = 1; i <= 30; i++) {
  clave[String(i)] = respuestasCorrectas[i]; // viene de tu BD
}

const formData = new FormData();
formData.append('imagen', archivoImagen);
formData.append('modelo', 'cartilla30');
formData.append('clave', JSON.stringify(clave));
formData.append('puntos_correcto', '4');
formData.append('puntos_incorrecto', '-1');
formData.append('puntaje_posible', '120');

const resp = await fetch('http://localhost:8100/api/calificar', {
  method: 'POST',
  body: formData,
});
const data = await resp.json();

if (data.ok) {
  console.log(`Puntaje: ${data.resumen.puntaje} / ${data.resumen.puntaje_posible}`);
  console.log(`Porcentaje: ${data.resumen.porcentaje}%`);
  console.log(`Correctas: ${data.resumen.correctas}`);
  console.log(`Incorrectas: ${data.resumen.incorrectas}`);
  console.log(`Invalidas: ${data.resumen.invalidas}`);
}
```

**Respuesta exitosa:**

```json
{
  "ok": true,
  "modelo": "cartilla30",
  "num_preguntas": 30,
  "respuestas": [
    {"numero": 1, "detectada": "C", "correcta": "B", "puntos": -1.0, "marca": "X"},
    {"numero": 2, "detectada": "A", "correcta": "A", "puntos": 4.0,  "marca": "C"},
    {"numero": 3, "detectada": "",  "correcta": "D", "puntos": null,  "marca": null},
    {"numero": 4, "detectada": "AB","correcta": "A", "puntos": -1.0, "marca": "I"}
  ],
  "resumen": {
    "correctas": 12,
    "incorrectas": 10,
    "invalidas": 3,
    "sin_respuesta": 5,
    "puntaje": 35.0,
    "puntaje_posible": 120.0,
    "porcentaje": 29.17
  },
  "imagen_verificada": "iVBORw0KGgo...",
  "calidad_imagen": {
    "nitidez": 245.3,
    "brillo_medio": 178.0,
    "contraste": 67.2,
    "resolucion_min": 1200,
    "ancho": 2804,
    "alto": 2336,
    "es_aceptable": true,
    "advertencias": [],
    "error_bloqueante": null
  },
  "calidad_alineacion": null
}
```

**Valores de `marca`:**

| Valor | Significado |
|-------|-------------|
| `"C"` | Correcta -- la letra detectada coincide con la clave |
| `"X"` | Incorrecta -- la letra detectada no coincide |
| `"I"` | Invalida -- se detectaron 2 o mas letras en la misma pregunta (multi-marca) |
| `null`| Sin respuesta o sin clave para esa pregunta |

---

### POST /api/revisar

Igual que `/api/calificar` pero ademas genera una imagen de revision con circulos de color y la guarda en el servidor. Mismos campos de entrada que `/api/calificar`.

La imagen marca:
- Verde: respuesta correcta (1 letra que coincide con la clave)
- Rojo: respuesta incorrecta (1 letra que no coincide)
- Rojo: multi-marca invalida (2+ letras detectadas en una pregunta)
- Sin marca: pregunta omitida (sin respuesta detectada)

**Ejemplo con curl:**

```bash
curl -X POST http://localhost:8100/api/revisar \
  -F "imagen=@cartilla.jpg" \
  -F "modelo=cartilla30" \
  -F 'clave={"1":"B","2":"A","3":"C"}' \
  -F "puntos_correcto=4" \
  -F "puntos_incorrecto=-1"
```

**Respuesta exitosa (campos adicionales respecto a /api/calificar):**

```json
{
  "ok": true,
  "modelo": "cartilla30",
  "num_preguntas": 30,
  "respuestas": [...],
  "resumen": {...},
  "imagen_revision_url": "/uploads/debug/30_20260325_143000.png",
  "ruta_debug": "debug/30_20260325_143000.png",
  "calidad_imagen": {
    "nitidez": 245.3,
    "brillo_medio": 178.0,
    "contraste": 67.2,
    "resolucion_min": 1200,
    "ancho": 2804,
    "alto": 2336,
    "es_aceptable": true,
    "advertencias": [],
    "error_bloqueante": null
  },
  "calidad_alineacion": null
}
```

| Campo | Descripcion |
|-------|-------------|
| `imagen_revision_url` | URL relativa de la imagen generada. Acceder con `GET http://localhost:8100{url}` |
| `ruta_debug` | Ruta del archivo dentro de `uploads/`. Util para referencia interna |
| `calidad_imagen` | Metricas de calidad (ver `/api/detectar` para detalle de campos) |
| `calidad_alineacion` | Calidad de alineacion ORB (null si no aplica) |

La imagen se puede descargar o mostrar directamente desde el navegador o frontend:

```html
<img src="http://localhost:8100/uploads/debug/30_20260325_143000.png" alt="Revision">
```

---

## Manejo de errores

Todos los endpoints retornan errores HTTP estandar con detalle en JSON.

| Codigo | Situacion | Ejemplo de respuesta |
|--------|-----------|----------------------|
| 400 | Imagen vacia, formato no soportado, o clave JSON invalida | `{"detail": "La imagen esta vacia."}` |
| 404 | Modelo de plantilla no existe | `{"detail": "Modelo 'cartilla50' no encontrado. Disponibles: ['cartilla30', 'cartilla100']"}` |
| 413 | Imagen excede 25 MB | `{"detail": "La imagen excede el limite de 25 MB."}` |
| 422 | Falta campo requerido (ej: `clave` en `/api/calificar`) | Detalle de validacion de FastAPI |

Cuando la deteccion falla internamente (imagen ilegible, motor OMR error), el HTTP es 200 pero `ok` es `false`:

```json
{
  "ok": false,
  "error": "Error interno: No se pudieron detectar las burbujas",
  "modelo": "cartilla30"
}
```

Cuando la imagen es rechazada por calidad insuficiente, el HTTP es 200, `ok` es `false` y se incluye `calidad_imagen`:

```json
{
  "ok": false,
  "error": "La imagen está extremadamente oscura. Tome la foto con mejor iluminación.",
  "modelo": "cartilla30",
  "calidad_imagen": {
    "nitidez": 12.5,
    "brillo_medio": 15.0,
    "contraste": 8.0,
    "resolucion_min": 800,
    "ancho": 1200,
    "alto": 800,
    "es_aceptable": false,
    "advertencias": ["Imagen muy oscura (brillo=15). Busque mejor iluminación."],
    "error_bloqueante": "La imagen está extremadamente oscura. Tome la foto con mejor iluminación."
  }
}
```

Siempre verificar `data.ok` antes de procesar las respuestas.

---

## Ejemplo completo de integracion en PHP

```php
<?php

class ZipgradeAPI {
    private string $baseUrl;

    public function __construct(string $baseUrl = 'http://localhost:8100') {
        $this->baseUrl = rtrim($baseUrl, '/');
    }

    public function salud(): array {
        return $this->get('/api/salud');
    }

    public function plantillas(): array {
        return $this->get('/api/plantillas');
    }

    public function detectar(string $rutaImagen, string $modelo = 'cartilla30'): array {
        return $this->postMultipart('/api/detectar', $rutaImagen, [
            'modelo' => $modelo,
        ]);
    }

    public function calificar(
        string $rutaImagen,
        array $clave,
        string $modelo = 'cartilla30',
        float $puntosCorreecto = 4.0,
        float $puntosIncorrecto = -1.0,
        float $puntajePosible = 100.0,
    ): array {
        return $this->postMultipart('/api/calificar', $rutaImagen, [
            'modelo' => $modelo,
            'clave' => json_encode($clave),
            'puntos_correcto' => (string) $puntosCorreecto,
            'puntos_incorrecto' => (string) $puntosIncorrecto,
            'puntaje_posible' => (string) $puntajePosible,
        ]);
    }

    public function revisar(
        string $rutaImagen,
        array $clave,
        string $modelo = 'cartilla30',
        float $puntosCorreecto = 4.0,
        float $puntosIncorrecto = -1.0,
        float $puntajePosible = 100.0,
    ): array {
        return $this->postMultipart('/api/revisar', $rutaImagen, [
            'modelo' => $modelo,
            'clave' => json_encode($clave),
            'puntos_correcto' => (string) $puntosCorreecto,
            'puntos_incorrecto' => (string) $puntosIncorrecto,
            'puntaje_posible' => (string) $puntajePosible,
        ]);
    }

    public function urlImagen(string $imagenRevisionUrl): string {
        return $this->baseUrl . $imagenRevisionUrl;
    }

    private function get(string $path): array {
        $ch = curl_init($this->baseUrl . $path);
        curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
        curl_setopt($ch, CURLOPT_TIMEOUT, 30);
        $response = curl_exec($ch);
        $httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);

        if ($httpCode >= 400) {
            throw new RuntimeException("HTTP $httpCode: $response");
        }
        return json_decode($response, true);
    }

    private function postMultipart(string $path, string $rutaImagen, array $campos): array {
        $mime = mime_content_type($rutaImagen) ?: 'image/jpeg';
        $campos['imagen'] = new CURLFile($rutaImagen, $mime, basename($rutaImagen));

        $ch = curl_init($this->baseUrl . $path);
        curl_setopt($ch, CURLOPT_POST, true);
        curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
        curl_setopt($ch, CURLOPT_TIMEOUT, 60);
        curl_setopt($ch, CURLOPT_POSTFIELDS, $campos);
        $response = curl_exec($ch);
        $httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);

        if ($httpCode >= 400) {
            throw new RuntimeException("HTTP $httpCode: $response");
        }
        return json_decode($response, true);
    }
}

// --- Uso ---

$api = new ZipgradeAPI('http://localhost:8100');

// Verificar servicio
$salud = $api->salud();
echo "Servicio: {$salud['status']}, plantillas: {$salud['plantillas_disponibles']}\n";

// Detectar respuestas
$resultado = $api->detectar('/ruta/a/cartilla_escaneada.jpg', 'cartilla30');
if ($resultado['ok']) {
    foreach ($resultado['respuestas'] as $r) {
        echo "Pregunta {$r['numero']}: {$r['detectada']}\n";
    }
}

// Calificar con clave
$clave = ['1' => 'B', '2' => 'A', '3' => 'C']; // ... hasta 30
$calificacion = $api->calificar('/ruta/a/cartilla.jpg', $clave, 'cartilla30');
if ($calificacion['ok']) {
    $res = $calificacion['resumen'];
    echo "Puntaje: {$res['puntaje']} / {$res['puntaje_posible']} ({$res['porcentaje']}%)\n";
    echo "Correctas: {$res['correctas']}, Incorrectas: {$res['incorrectas']}, ";
    echo "Invalidas: {$res['invalidas']}, Sin respuesta: {$res['sin_respuesta']}\n";
}

// Revisar con imagen
$revision = $api->revisar('/ruta/a/cartilla.jpg', $clave, 'cartilla30');
if ($revision['ok'] && $revision['imagen_revision_url']) {
    $urlImagen = $api->urlImagen($revision['imagen_revision_url']);
    echo "Imagen de revision: $urlImagen\n";
    // Mostrar en HTML: <img src="$urlImagen">
}
```

---

## Ejemplo completo de integracion en JavaScript

```javascript
class ZipgradeAPI {
  constructor(baseUrl = 'http://localhost:8100') {
    this.baseUrl = baseUrl.replace(/\/$/, '');
  }

  async salud() {
    const resp = await fetch(`${this.baseUrl}/api/salud`);
    return resp.json();
  }

  async plantillas() {
    const resp = await fetch(`${this.baseUrl}/api/plantillas`);
    return resp.json();
  }

  async detectar(archivoImagen, modelo = 'cartilla30') {
    const form = new FormData();
    form.append('imagen', archivoImagen);
    form.append('modelo', modelo);

    const resp = await fetch(`${this.baseUrl}/api/detectar`, {
      method: 'POST',
      body: form,
    });
    return resp.json();
  }

  async calificar(archivoImagen, clave, opciones = {}) {
    const {
      modelo = 'cartilla30',
      puntosCorreecto = 4.0,
      puntosIncorrecto = -1.0,
      puntajePosible = 100.0,
    } = opciones;

    const form = new FormData();
    form.append('imagen', archivoImagen);
    form.append('modelo', modelo);
    form.append('clave', JSON.stringify(clave));
    form.append('puntos_correcto', String(puntosCorreecto));
    form.append('puntos_incorrecto', String(puntosIncorrecto));
    form.append('puntaje_posible', String(puntajePosible));

    const resp = await fetch(`${this.baseUrl}/api/calificar`, {
      method: 'POST',
      body: form,
    });
    return resp.json();
  }

  async revisar(archivoImagen, clave, opciones = {}) {
    const {
      modelo = 'cartilla30',
      puntosCorreecto = 4.0,
      puntosIncorrecto = -1.0,
      puntajePosible = 100.0,
    } = opciones;

    const form = new FormData();
    form.append('imagen', archivoImagen);
    form.append('modelo', modelo);
    form.append('clave', JSON.stringify(clave));
    form.append('puntos_correcto', String(puntosCorreecto));
    form.append('puntos_incorrecto', String(puntosIncorrecto));
    form.append('puntaje_posible', String(puntajePosible));

    const resp = await fetch(`${this.baseUrl}/api/revisar`, {
      method: 'POST',
      body: form,
    });
    return resp.json();
  }

  urlImagen(imagenRevisionUrl) {
    return `${this.baseUrl}${imagenRevisionUrl}`;
  }
}

// --- Uso desde un formulario HTML ---

const api = new ZipgradeAPI('http://localhost:8100');

document.getElementById('formCalificar').addEventListener('submit', async (e) => {
  e.preventDefault();
  const archivo = document.getElementById('inputImagen').files[0];
  const clave = { '1': 'B', '2': 'A', '3': 'C' }; // desde tu sistema

  const data = await api.revisar(archivo, clave, { modelo: 'cartilla30' });

  if (data.ok) {
    document.getElementById('puntaje').textContent =
      `${data.resumen.puntaje} / ${data.resumen.puntaje_posible} (${data.resumen.porcentaje}%)`;

    if (data.imagen_revision_url) {
      document.getElementById('imgRevision').src = api.urlImagen(data.imagen_revision_url);
    }
  }
});
```

---

## Autenticacion

Cuando el servidor tiene un archivo `api_keys.json` configurado, todas las rutas `/api/*` (excepto `/api/salud`) requieren el header `X-API-Key`.

```bash
curl -X POST http://localhost:8100/api/detectar \
  -H "X-API-Key: tu-api-key-aqui" \
  -F "imagen=@cartilla.jpg" \
  -F "modelo=cartilla30"
```

**Codigos de error de autenticacion:**

| Codigo | Significado |
|--------|-------------|
| 401    | API key invalida, inactiva, o no enviada |
| 429    | Limite diario de requests excedido |

**Headers de rate limiting** (presentes cuando la key tiene limite diario):

| Header | Descripcion |
|--------|-------------|
| X-RateLimit-Limit | Limite diario configurado para la key |
| X-RateLimit-Remaining | Requests restantes para hoy |

**Header de trazabilidad** (siempre presente):

| Header | Descripcion |
|--------|-------------|
| X-Request-ID | Identificador unico del request (para soporte/debug) |

Si la API no tiene `api_keys.json`, funciona sin autenticacion (modo desarrollo).

---

## Parametros opcionales nuevos

Los endpoints `/api/detectar`, `/api/calificar` y `/api/revisar` aceptan estos parametros adicionales:

| Parametro | Tipo | Default | Descripcion |
|-----------|------|---------|-------------|
| incluir_imagen | bool | true | Si es false, omite el campo `imagen_verificada` base64 (reduce tamano de respuesta) |
| preprocesar | bool | false | Activa CropPage para fotos tomadas con celular (no escaner) |

El parametro `preprocesar=true` es util cuando la imagen no es un escaneo directo sino una foto de la cartilla, ya que aplica recorte automatico antes del analisis OMR.

---

## Notas importantes para la integracion

### La API es stateless

El servicio no almacena nada entre requests. No hay sesiones, no hay usuarios, no hay base de datos. Cada request es independiente. El sistema que consume la API es responsable de:

- Almacenar las imagenes originales escaneadas
- Almacenar las claves de respuestas por examen
- Almacenar los resultados de calificacion
- Gestionar la relacion alumno-examen-resultado

### Multi-marca

Si el motor OMR detecta 2 o mas letras marcadas en una misma pregunta, el campo `detectada` contendra ambas letras concatenadas (ej: `"AB"`) y la `marca` sera `"I"` (invalida). Esto se penaliza igual que una respuesta incorrecta.

### Imagen de revision

Las imagenes generadas por `/api/revisar` se guardan en `uploads/debug/` con formato `<numpreguntas>_<YYYYMMDD>_<HHmmss>.png`. Son accesibles via HTTP mientras el servidor este corriendo. Se eliminan automaticamente despues de 14 dias (configurable via `DIAS_RETENCION_DEBUG` en `configuracion.py`).

### Tiempos de respuesta

La deteccion OMR es CPU-intensiva. Tiempos aproximados en hardware modesto:

| Modelo | Tiempo promedio |
|--------|----------------|
| cartilla30 | 1-3 segundos |
| cartilla100 | 2-5 segundos |

Configurar timeout del cliente a al menos 30 segundos para imagenes grandes o servidores lentos.

### CORS

La API tiene CORS habilitado para todos los origenes (`*`). En produccion, restringir a los dominios que realmente consuman la API editando `zipdetector/api/app.py`.

### Formato de la clave

La clave es un objeto JSON donde las claves son numeros de pregunta como strings y los valores son las letras correctas:

```json
{"1": "B", "2": "A", "3": "C", "4": "D", "5": "E"}
```

- Las claves deben ser strings numericos, no enteros
- Los valores deben ser letras mayusculas (A-E)
- No es necesario incluir todas las preguntas; las preguntas sin clave no se califican
- Se envia como campo de texto en el formulario, no como JSON body

---

## Requisitos para levantar el servicio

### Desarrollo

```bash
python -m venv venv
pip install -r requirements.txt
python main.py --host 0.0.0.0 --port 8100 --reload
```

### Produccion (con Docker -- recomendado)

```bash
# Configurar API keys
cp api_keys.example.json api_keys.json
# Editar api_keys.json con las keys reales

# Levantar (API + nginx reverse proxy)
cd docker
docker compose up -d --build
```

El despliegue Docker incluye:
- 4 workers Gunicorn para procesamiento paralelo
- nginx como reverse proxy con rate limiting por IP
- Health checks automaticos
- Limite de memoria (2 GB) para evitar OOM
- Soporte para HTTPS (descomentar bloque SSL en `docker/nginx/conf.d/default.conf`)
- Archivos estaticos servidos directamente por nginx

Ver guia completa: [`docker/DESPLIEGUE.md`](../docker/DESPLIEGUE.md)

### Produccion (sin Docker)

```bash
python main.py --workers 4 --port 8100
```

Sin Docker, se recomienda colocar la API detras de un reverse proxy (nginx, Caddy) para HTTPS y rate limiting centralizado.
