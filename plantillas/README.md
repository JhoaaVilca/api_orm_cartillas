# Guia para crear plantillas

Cada carpeta dentro de `plantillas/` es un modelo de examen independiente. El motor OMR usa las coordenadas exactas definidas aqui para saber donde leer las burbujas en la imagen.

---

## Estructura de una plantilla

```
plantillas/
|-- cartilla30/                    # Nombre del modelo (se usa en el API como "modelo")
|   |-- template.json              # OBLIGATORIO: coordenadas de burbujas
|   |-- config.json                # OPCIONAL: configuracion de procesamiento
|   |-- omr_marker.png             # OBLIGATORIO si usa CropOnMarkers: recorte de un marcador
|   |-- cartilla_referencia.png    # RECOMENDADO: imagen limpia para calibracion y tests
```

---

## Convenciones de nombres

| Preguntas | Nombre de carpeta | outputColumns | Notas |
| --------- | ----------------- | ------------- | ----- |
| 20        | cartilla20        | "q1..20"      | Pendiente |
| 20        | academia20        | "q1..20"      | Vertical APAEC: FeatureBasedAlignment, 2 columnas x 10 filas |
| 30        | cartilla30        | "q1..30"      | Funcionando |
| 50        | cartilla50        | "q1..50"      | Pendiente |
| 50        | academia50        | "q1..50"      | Vertical APAEC: FeatureBasedAlignment, 5 bloques (2 arriba + 3 abajo) |
| 100       | cartilla100       | "q1..100"     | Funcionando |
| 100       | academia100       | "q1..100"     | Horizontal APAEC (reemplazado por academia100v1) |
| 100 + DNI | academia100v1     | "q1..100", "d0..7" | Horizontal APAEC v1: FeatureBasedAlignment, DNI 8 digitos, validacion de calidad |
| 100 + DNI | academia100v2     | "q1..100", "d0..7" | Vertical APAEC v2: FeatureBasedAlignment, 10 bloques MCQ + DNI 8 digitos |

---

## Diseno de la cartilla impresa

La cartilla fisica es lo mas importante. Un mal diseno arruina la deteccion sin importar que tan bien este calibrado el software.

### Marcadores fiduciales (esquinas)

Los marcadores son cuadrados negros solidos ubicados en las 4 esquinas de la zona de respuestas. Son OBLIGATORIOS si se van a usar fotos de celular. Permiten al motor:

1. Detectar donde esta la cartilla dentro de la foto
2. Corregir rotacion e inclinacion
3. Corregir perspectiva (angulo de la camara)
4. Recortar solo la zona util

### Diagrama de la cartilla

```
+================================================================+
|                         LOGO / TITULO                          |
|                      CARTILLA RESPUESTA                        |
|----------------------------------------------------------------|
|  Nombre: ___________________  Grado: ______  Fecha: ________   |
+================================================================+
|                                                                |
|  [M1]                                              [M2]        |
|             CODIGO                                             |
|             1  2  3  4  5                                      |
|                                                                |
|             A  B  C  D  E            A  B  C  D  E             |
|       1     O  O  O  O  O      16    O  O  O  O  O             |
|       2     O  O  O  O  O      17    O  O  O  O  O             |
|       3     O  O  O  O  O      18    O  O  O  O  O             |
|       4     O  O  O  O  O      19    O  O  O  O  O             |
|       5     O  O  O  O  O      20    O  O  O  O  O             |
|       6     O  O  O  O  O      21    O  O  O  O  O             |
|       7     O  O  O  O  O      22    O  O  O  O  O             |
|       8     O  O  O  O  O      23    O  O  O  O  O             |
|       9     O  O  O  O  O      24    O  O  O  O  O             |
|       10    O  O  O  O  O      25    O  O  O  O  O             |
|       11    O  O  O  O  O      26    O  O  O  O  O             |
|       12    O  O  O  O  O      27    O  O  O  O  O             |
|       13    O  O  O  O  O      28    O  O  O  O  O             |
|       14    O  O  O  O  O      29    O  O  O  O  O             |
|       15    O  O  O  O  O      30    O  O  O  O  O             |
|                                                                |
|  [M3]                                              [M4]        |
|                                                                |
+================================================================+

[M1] [M2] [M3] [M4] = Marcadores fiduciales (cuadrados negros solidos)
O = Burbuja de respuesta
```

### Detalle de un marcador

```
+--------+
|        |
|  ####  |     Cuadrado negro solido
|  ####  |     Sin borde, sin gradiente
|  ####  |     Fondo blanco alrededor
|        |
+--------+

Tamano impreso: 8-12 mm por lado
Color: negro 100% (RGB 0,0,0)
Fondo circundante: blanco puro, minimo 5 mm libres
```

### Especificaciones del marcador

| Aspecto                | Requisito                                                   |
| ---------------------- | ----------------------------------------------------------- |
| Forma                  | Cuadrado solido, bordes rectos                              |
| Color                  | Negro 100% (#000000)                                        |
| Tamano impreso         | 8 a 12 mm por lado                                          |
| Los 4 identicos        | Exactamente el mismo tamano y forma                         |
| Contraste              | Negro puro sobre fondo blanco, sin degradados               |
| Posicion               | En las 4 esquinas de la ZONA DE BURBUJAS                    |
| Margen interior        | Minimo 5 mm entre el marcador y la primera burbuja          |
| Margen exterior        | Minimo 5 mm de blanco alrededor del marcador                |
| Sin texto encima       | Nada debe tocar ni solapar el marcador                      |
| Sin bordes decorativos | Nada de lineas o recuadros que se confundan con el marcador |

### Zona de deteccion vs zona impresa

```
+================================================================+
|                                                                |
|  ZONA IMPRESA (todo el papel)                                  |
|  - Logo, titulo, nombre, grado, fecha                          |
|  - El motor NO lee esta zona                                   |
|                                                                |
|  +----------------------------------------------------------+  |
|  |                                                          |  |
|  |  ZONA DE DETECCION (entre los 4 marcadores)              |  |
|  |  - Marcadores [M1] [M2] [M3] [M4] en las esquinas        |  |
|  |  - Burbujas de respuesta                                 |  |
|  |  - El motor SOLO lee esta zona despues del recorte       |  |
|  |                                                          |  |
|  +----------------------------------------------------------+  |
|                                                                |
+================================================================+
```

Cuando se usa CropOnMarkers, el motor recorta la imagen usando los 4 marcadores como puntos de referencia. Las coordenadas de `origin` en template.json se miden respecto a la imagen recortada, NO respecto al papel completo.

### Como funciona el recorte por marcadores

```
PASO 1: Foto del celular (con fondo, rotada, con perspectiva)

    +----------------------------------+
    |  ,----------------------------,  |
    | /  [M1]              [M2]    /   |
    |/     O O O O O              /    |
    |      O O O O O             /     |
    |      O O O O O            /      |
    |\     O O O O O           /       |
    | \  [M3]              [M4]        |
    |  '----------------------------'  |
    +----------------------------------+

PASO 2: Motor detecta los 4 marcadores por template matching

    Busca [M1] en cuadrante superior-izquierdo
    Busca [M2] en cuadrante superior-derecho
    Busca [M3] en cuadrante inferior-izquierdo
    Busca [M4] en cuadrante inferior-derecho

PASO 3: Transformacion de perspectiva (four_point_transform)

    +----------------------------+
    | [M1]                  [M2] |
    |                            |
    |        A  B  C  D  E       |
    |     1  O  O  O  O  O       |
    |     2  O  O  O  O  O       |
    |     ...                    |
    |                            |
    | [M3]                  [M4] |
    +----------------------------+

    Imagen perfectamente recta y recortada.
    Ahora las coordenadas de template.json funcionan.
```

### Archivo omr_marker.png

Es un recorte de UN solo marcador de la imagen de referencia. Pasos:

1. Abrir `cartilla_referencia.png` en un editor de imagenes
2. Seleccionar uno de los cuadros negros de esquina
3. Recortarlo con un pequeno margen de blanco alrededor (2-3 px)
4. Guardarlo como `omr_marker.png` en la carpeta de la plantilla

Ejemplo visual del recorte:

```
Imagen original:                    omr_marker.png:
+---------------------------+       +------+
| [###]            [###]    |       |      |
|                           |       | #### |
|        O O O O O          |  =>   | #### |
|        O O O O O          |       |      |
| [###]            [###]    |       +------+
+---------------------------+       ~30x30 px
```

---

## template.json (obligatorio)

Este archivo le dice al motor exactamente donde estan las burbujas en la imagen. Cada valor se mide en pixeles respecto a la imagen redimensionada a `pageDimensions`.

### Ejemplo: imagenes escaneadas (sin marcadores)

Para imagenes que ya vienen perfectamente alineadas (escaner, PDF):

```json
{
  "pageDimensions": [1600, 2200],
  "bubbleDimensions": [34, 34],
  "outputColumns": ["q1..30"],
  "preProcessors": [],
  "fieldBlocks": {
    "MCQ_Column_Izq_Q1_15": {
      "fieldType": "QTYPE_MCQ5",
      "fieldLabels": ["q1..15"],
      "origin": [456, 907],
      "bubblesGap": 62,
      "labelsGap": 72
    },
    "MCQ_Column_Der_Q16_30": {
      "fieldType": "QTYPE_MCQ5",
      "fieldLabels": ["q16..30"],
      "origin": [937, 907],
      "bubblesGap": 62,
      "labelsGap": 72
    }
  }
}
```

### Ejemplo: fotos de celular (con marcadores)

Para imagenes tomadas con celular que necesitan correccion de perspectiva:

```json
{
  "pageDimensions": [1600, 2200],
  "bubbleDimensions": [34, 34],
  "outputColumns": ["q1..30"],
  "preProcessors": [
    {
      "name": "CropOnMarkers",
      "options": {
        "relativePath": "omr_marker.png",
        "sheetToMarkerWidthRatio": 17,
        "min_matching_threshold": 0.3,
        "max_matching_variation": 0.41,
        "marker_rescale_range": [35, 100],
        "marker_rescale_steps": 10
      }
    }
  ],
  "fieldBlocks": {
    "MCQ_Column_Izq_Q1_15": {
      "fieldType": "QTYPE_MCQ5",
      "fieldLabels": ["q1..15"],
      "origin": [200, 300],
      "bubblesGap": 62,
      "labelsGap": 72
    },
    "MCQ_Column_Der_Q16_30": {
      "fieldType": "QTYPE_MCQ5",
      "fieldLabels": ["q16..30"],
      "origin": [700, 300],
      "bubblesGap": 62,
      "labelsGap": 72
    }
  }
}
```

NOTA: Los valores de `origin` cambian cuando se usa CropOnMarkers porque ahora se miden respecto a la imagen recortada (solo la zona entre marcadores), no la cartilla completa.

### Referencia de campos de preProcessors (CropOnMarkers)

| Campo                   | Tipo       | Default          | Descripcion                                                         |
| ----------------------- | ---------- | ---------------- | ------------------------------------------------------------------- |
| relativePath            | string     | "omr_marker.jpg" | Ruta al archivo del marcador, relativa a la carpeta de la plantilla |
| sheetToMarkerWidthRatio | numero     | --               | Ancho total de la cartilla / ancho del marcador impreso             |
| min_matching_threshold  | float      | 0.3              | Umbral minimo de coincidencia (0 a 1). Menor = mas permisivo        |
| max_matching_variation  | float      | 0.41             | Diferencia maxima entre el mejor y peor cuadrante                   |
| marker_rescale_range    | [min, max] | [35, 100]        | Rango de escalas para buscar el marcador (porcentaje)               |
| marker_rescale_steps    | numero     | 10               | Cantidad de pasos de escala a probar                                |

### Referencia de campos generales

| Campo            | Tipo          | Descripcion                                                                  |
| ---------------- | ------------- | ---------------------------------------------------------------------------- |
| pageDimensions   | [ancho, alto] | Resolucion a la que el motor redimensiona la imagen internamente             |
| bubbleDimensions | [ancho, alto] | Tamano en pixeles de cada burbuja individual                                 |
| outputColumns    | ["q1..N"]     | Rango total de preguntas que produce este modelo                             |
| preProcessors    | []            | Lista de preprocesadores (vacio para escaneos, con CropOnMarkers para fotos) |
| fieldBlocks      | {}            | Bloques de burbujas: uno por cada columna de preguntas                       |

### Referencia de fieldBlock

| Campo       | Tipo      | Descripcion                                                               |
| ----------- | --------- | ------------------------------------------------------------------------- |
| fieldType   | string    | Tipo de pregunta. Usar "QTYPE_MCQ5" para 5 opciones (A-E)                 |
| fieldLabels | ["qN..M"] | Rango de preguntas que cubre este bloque                                  |
| origin      | [x, y]    | Pixel del centro de la primera burbuja (pregunta N, opcion A)             |
| bubblesGap  | numero    | Distancia horizontal en pixeles entre centros de opciones (A->B->C->D->E) |
| labelsGap   | numero    | Distancia vertical en pixeles entre centros de preguntas consecutivas     |

### Tipos de fieldType disponibles

| fieldType  | Opciones  |
| ---------- | --------- |
| QTYPE_MCQ4 | A B C D   |
| QTYPE_MCQ5 | A B C D E |

---

## config.json (opcional)

Controla como se procesa la imagen antes de la deteccion.

### Ejemplo minimo (imagenes escaneadas limpias)

```json
{
  "dimensions": {
    "display_height": 2480,
    "display_width": 1640,
    "processing_height": 820,
    "processing_width": 666
  },
  "outputs": {
    "show_image_level": 4,
    "save_image_level": 0,
    "save_detections": true,
    "filter_out_multimarked_files": false
  },
  "threshold_params": {
    "PAGE_TYPE_FOR_THRESHOLD": "white"
  }
}
```

### Notas sobre config.json

- `PAGE_TYPE_FOR_THRESHOLD`: usar `"white"` para cartillas con fondo blanco
- `filter_out_multimarked_files`: `false` permite detectar incluso si hay marcas multiples
- Si no existe `config.json`, el motor usa valores por defecto (generalmente funciona bien)

---

## Imagen de referencia (recomendado)

Incluir una imagen PNG de la cartilla con marcas conocidas. Sirve para:

- **Calibracion**: medir las coordenadas de origin, gaps y dimensiones
- **Tests automatizados**: verificar que la deteccion funciona al ejecutar `pytest`
- **Documentacion visual**: saber como luce la cartilla de este modelo

Nombre sugerido: `cartilla_referencia.png`

### Requisitos de la imagen

- Formato: PNG o JPG
- Resolucion: preferiblemente alta (1600x2200 px o superior)
- Orientacion: vertical, sin rotacion
- Fondo: blanco, limpio, sin sombras
- Burbujas: circulos claros, bien definidos
- Marcadores: visibles, sin obstruccion, completamente negros

---

## Proceso de calibracion paso a paso

Crear una plantilla nueva requiere medir coordenadas con precision. No es automatico.

### 1. Preparar la imagen de referencia

Escanear o generar la cartilla en alta resolucion. Guardarla como PNG.

### 2. Extraer el marcador (si usa CropOnMarkers)

Abrir la imagen, recortar uno de los cuadros negros de esquina con 2-3 px de blanco alrededor. Guardarlo como `omr_marker.png`.

### 3. Determinar pageDimensions

Elegir una resolucion de trabajo. El motor redimensiona toda imagen a estas dimensiones antes de procesar. Recomendado: `[1600, 2200]` para cartillas A4 verticales.

### 4. Medir origin de cada bloque

Abrir la imagen en un editor que muestre coordenadas de pixel (Paint, GIMP, Photoshop).

Si usa CropOnMarkers: medir sobre la imagen YA RECORTADA (solo la zona entre marcadores).
Si no usa marcadores: medir sobre la imagen completa.

Si la imagen tiene resolucion diferente a pageDimensions, escalar:

```
x_template = x_imagen * (pageDimensions[0] / ancho_imagen_real)
y_template = y_imagen * (pageDimensions[1] / alto_imagen_real)
```

Buscar el centro de la primera burbuja (pregunta 1, opcion A) de cada columna.

### 5. Medir bubblesGap

Distancia horizontal entre el centro de la opcion A y el centro de la opcion B de la misma pregunta.

```
         A        B        C        D        E
         O--------O--------O--------O--------O
         |<------>|
         bubblesGap (ej: 62 px)
```

### 6. Medir labelsGap

Distancia vertical entre el centro de la pregunta 1 y el centro de la pregunta 2.

```
  1      O  O  O  O  O
         |
         | labelsGap (ej: 72 px)
         |
  2      O  O  O  O  O
```

### 7. Medir bubbleDimensions

Ancho y alto de una sola burbuja. Recomendado: ligeramente menor al tamano real para evitar leer bordes.

```
         +----+
         | OO |  bubbleDimensions: [34, 34]
         | OO |
         +----+
```

### 8. Validar

Ejecutar la deteccion contra la imagen de referencia y verificar que detecte el 100% correctamente. Si no, ajustar origin y gaps en incrementos de 1-2 px.

```powershell
.\venv\Scripts\python.exe tools\probar_deteccion.py "plantillas\<nombre>\cartilla_referencia.png" <nombre>
```

### 9. Agregar tests

Crear o actualizar tests en `tests/` que validen la deteccion con la nueva plantilla.

---

## Distribucion de columnas segun cantidad de preguntas

Sugerencias para la organizacion de fieldBlocks:

| Modelo      | Columnas | Distribucion                                               |
| ----------- | -------- | ---------------------------------------------------------- |
| cartilla20  | 2        | Col1: q1..10, Col2: q11..20                                |
| cartilla30  | 2        | Col1: q1..15, Col2: q16..30                                |
| cartilla50  | 2        | Col1: q1..25, Col2: q26..50                                |
| cartilla100 | 4        | Col1: q1..25, Col2: q26..50, Col3: q51..75, Col4: q76..100 |

Diagrama para 100 preguntas (4 columnas):

```
[M1]                                                          [M2]
       A B C D E     A B C D E     A B C D E     A B C D E
  1    O O O O O  26 O O O O O  51 O O O O O  76 O O O O O
  2    O O O O O  27 O O O O O  52 O O O O O  77 O O O O O
  ..   . . . . .  .. . . . . .  .. . . . . .  .. . . . . .
  25   O O O O O  50 O O O O O  75 O O O O O  100 O O O O O
[M3]                                                          [M4]
```

---

## Guia de fotografia para el usuario final

Cuando el usuario toma la foto con el celular, debe seguir estas pautas:

```
CORRECTO:                           INCORRECTO:

+----------------------------+      +----------------------------+
|                            |      |         ####               |
| [M1]                [M2]  |      |   [M1]     ///  [M2]      |
|                            |      |         sombra             |
|   O  O  O  O  O           |      |   O  O  O  O  O           |
|   O  O  O  O  O           |      |   O  O  O  O  O           |
|   O  O  O  O  O           |      |   O  O  O  O  O           |
|                            |      |           dedo--\          |
| [M3]                [M4]  |      | [M3]           [##]       |
|                            |      |                            |
+----------------------------+      +----------------------------+
- 4 marcadores visibles             - Sombra sobre marcador
- Sin sombras                       - Dedo tapando marcador
- Fondo uniforme                    - Marcador cortado
- Cartilla completa en cuadro       - Deteccion FALLARA
```

### Reglas para buena captura

| Regla                          | Por que                                                  |
| ------------------------------ | -------------------------------------------------------- |
| Los 4 marcadores deben verse   | Si falta uno, el recorte falla                           |
| Sin dedos sobre los marcadores | El dedo oculta el patron negro                           |
| Sin sombras fuertes            | Las sombras reducen el contraste del marcador            |
| Cartilla sobre fondo claro     | El fondo oscuro puede confundir la deteccion de esquinas |
| Foto lo mas recta posible      | Menos distorsion = mejor resultado                       |
| Buena iluminacion              | Luz uniforme, sin flash directo que genere reflejos      |
| Toda la cartilla en el cuadro  | No cortar esquinas                                       |

---

## Errores comunes

| Problema                               | Causa probable                                     | Solucion                                       |
| -------------------------------------- | -------------------------------------------------- | ---------------------------------------------- |
| Detecta letras incorrectas             | origin desplazado unos pixeles                     | Recalibrar origin con editor de imagen         |
| Detecta "" (vacio) en todas            | origin muy lejos de las burbujas reales            | Verificar escala de coordenadas                |
| Solo falla en las ultimas preguntas    | labelsGap incorrecto (error se acumula)            | Medir gap entre primera y ultima, dividir      |
| Detecta la opcion de al lado           | bubblesGap incorrecto                              | Medir distancia real entre centros             |
| La imagen no se procesa                | Falta template.json o nombre de carpeta incorrecto | Verificar estructura de archivos               |
| CropOnMarkers devuelve None            | Marcador no encontrado (tapado, sombra, cortado)   | Verificar foto, ajustar min_matching_threshold |
| Marcador detectado en lugar incorrecto | Hay otro cuadro negro en la imagen (logo, borde)   | Reducir max_matching_variation, limpiar diseno |
| Error "Marker not found at path"       | No existe omr_marker.png en la carpeta             | Recortar y guardar el archivo del marcador     |
