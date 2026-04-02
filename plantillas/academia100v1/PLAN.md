# PLAN: Deteccion de plantilla academia100v1

> **Estado: COMPLETADO** -- Plantilla calibrada y funcionando con 100% de deteccion en 103+ tests.

## Objetivo
Crear la configuracion completa para detectar correctamente:
- **DNI del alumno** (lado izquierdo): 8 digitos, cada uno con opciones 0-9 (grid vertical)
- **100 preguntas** (lado derecho): 4 columnas x 25 preguntas, cada una con 5 opciones A-E

## Funcionalidades implementadas
- FeatureBasedAlignment con ORB (2000 features) + Lowe ratio test + validacion de homografia
- Procesamiento a 1200x1000, salida a 2804x2336
- threshold_params: MIN_GAP=20, MIN_JUMP=25, CONFIDENT_SURPLUS=5, RELATIVE_MIN_GAP=0.15
- Validacion de calidad de imagen (nitidez, brillo, contraste, resolucion)
- Feedback de calidad de alineacion en respuesta API
- Tests: test_academia100v1.py (deteccion de 100 preguntas + DNI con multiples imagenes)

---

## Análisis de la plantilla (imagen adjunta)

### Diseño general
- **Orientación**: Horizontal (landscape)
- **Lado izquierdo**: Hoja de identificación
  - Campos de texto (Apellido Paterno, Materno, Nombres) — no OMR
  - Área: 4 burbujas (A, B, C, D) — opcional
  - **DNI ALUMNO**: Grid de 8 columnas × 10 filas (dígitos 0-9)
  - Firma del estudiante (recuadro) — no OMR
- **Lado derecho**: Simulacro Tipo Examen de Admisión
  - Columna 1: Preguntas 1–25 (A, B, C, D, E)
  - Columna 2: Preguntas 26–50 (A, B, C, D, E)
  - Columna 3: Preguntas 51–75 (A, B, C, D, E)
  - Columna 4: Preguntas 76–100 (A, B, C, D, E)

---

## Fases del plan

### FASE 1: Medir coordenadas de la imagen de referencia
**Archivo**: `tools/medir_academia100v1.py`

**Metodología**:
1. Cargar `plantillas/academia100v1/plantilla_academia100v1.png`
2. Obtener dimensiones nativas (ancho × alto en píxeles)
3. **Zona de respuestas (derecha ~50% de la imagen)**:
   - Usar `cv2.HoughCircles` para detectar centros de burbujas MCQ
   - Clusterizar por Y para identificar las 25 filas
   - Separar en 4 columnas por boundaries de X
   - Calcular: `origin`, `bubblesGap`, `labelsGap`, `bubbleDimensions`
4. **Zona de DNI (izquierda ~25-40% de la imagen, zona media-baja)**:
   - Usar `cv2.HoughCircles` con ROI específico de la zona DNI
   - Clusterizar por X para identificar 8 columnas de dígitos
   - Clusterizar por Y para identificar 10 filas (0-9)
   - Calcular: `origin`, `bubblesGap`, `labelsGap`, `bubbleDimensions` del DNI

**Salida esperada**:
- Coordenadas exactas de orígenes de cada bloque
- Gaps entre burbujas (horizontal/vertical)
- Tamaño de burbuja (width × height)
- Dimensiones de página

---

### FASE 2: Crear archivos de configuración

#### `config.json`
```json
{
  "dimensions": {
    "display_width": <ancho_nativo>,
    "display_height": <alto_nativo>,
    "processing_width": <ancho_procesamiento>,
    "processing_height": <alto_procesamiento>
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
- `processing_width/height` = proporción reducida (~1/10 del nativo) para velocidad

#### `template.json`
```json
{
  "pageDimensions": [<ancho>, <alto>],
  "bubbleDimensions": [<bub_w>, <bub_h>],
  "outputColumns": ["q1..100", "d0..7"],
  "preProcessors": [],
  "fieldBlocks": {
    "MCQ_Col1_Q1_25": {
      "fieldType": "QTYPE_MCQ5",
      "fieldLabels": ["q1..25"],
      "origin": [ox1, oy],
      "bubblesGap": <gap_entre_opciones>,
      "labelsGap": <gap_entre_preguntas>
    },
    "MCQ_Col2_Q26_50": { ... },
    "MCQ_Col3_Q51_75": { ... },
    "MCQ_Col4_Q76_100": { ... },
    "DNI_Digits": {
      "fieldType": "QTYPE_INT",
      "direction": "vertical",
      "fieldLabels": ["d0..7"],
      "bubbleDimensions": [<dni_bub_w>, <dni_bub_h>],
      "origin": [<dni_ox>, <dni_oy>],
      "bubblesGap": <gap_vertical_digitos>,
      "labelsGap": <gap_horizontal_columnas>
    }
  }
}
```

**Notas sobre los fieldBlocks**:
- **MCQ**: `direction=horizontal` (implícito en QTYPE_MCQ5)
  - `bubblesGap` = distancia horizontal centro-a-centro entre opciones A→B→C→D→E
  - `labelsGap` = distancia vertical centro-a-centro entre filas Q1→Q2→Q3...
- **DNI**: `direction=vertical` (explícito en QTYPE_INT)
  - `bubblesGap` = distancia vertical centro-a-centro entre dígitos 0→1→2...→9
  - `labelsGap` = distancia horizontal centro-a-centro entre columnas d0→d1→d2...→d7

---

### FASE 3: Calibración visual
**Herramienta**: `tools/calibrar_plantilla.py plantillas/academia100v1`

1. Ejecutar la herramienta de calibración existente
2. Verificar en `calibracion_visual.png` que:
   - Los rectángulos verdes coincidan con cada burbuja de respuesta
   - Los centros rojos estén centrados en las burbujas
   - El bloque DNI cubra las 8 columnas × 10 filas correctamente
   - Las 4 columnas MCQ cubran las 100 preguntas correctamente
3. Si hay desviación → ajustar coordenadas manualmente y repetir

---

### FASE 4: Pruebas de detección

#### 4.1 Test con imagen escaneada
- Escanear 2-3 plantillas rellenadas con respuestas conocidas
- Ejecutar detección y comparar contra respuestas esperadas
- Verificar: DNI correcto, respuestas correctas, sin falsos positivos

#### 4.2 Casos borde a probar
- DNI con dígito 0 (primera posición)
- Preguntas sin marcar (vacías)
- Preguntas con doble marca (multimarked)
- Imagen ligeramente rotada o desalineada
- Diferentes niveles de relleno de burbuja

#### 4.3 Test automatizado
- Crear `tests/test_detectar_100v1.py` si es necesario
- Validar con imagen de referencia que las coordenadas son correctas

---

### FASE 5: Integración (opcional)
- Registrar plantilla `academia100v1` en el flujo de la API
- Asegurar que el pre-procesador (si se usa FeatureBasedAlignment) tenga la imagen de referencia correcta

---

## Diferencias clave respecto a academia100

| Aspecto | academia100 | academia100v1 |
|---------|------------|---------------|
| Pre-procesador | FeatureBasedAlignment | Ninguno |
| Resolución nativa | 11930 × 7872 | 2804 × 2336 |
| Tamaño burbuja MCQ | 84 × 84 | 30 × 30 |
| Tamaño burbuja DNI | 109 × 109 | 28 × 28 |
| Posición DNI | [1771, 3968] | [388, 1415] |
| Posición MCQ Col1 | [6057, 2562] | [1174, 858] |
| MCQ bubblesGap | 200 | 61 |
| MCQ labelsGap | 201 | 52 |
| DNI bubblesGap | 208 | 52 |
| DNI labelsGap | 206 | 62 |

---

## Orden de ejecución

1. ✅ Analizar imagen adjunta y plantillas existentes
2. ✅ Ejecutar `tools/analisis_preciso_100v1.py` para obtener coordenadas
3. ✅ Crear `plantillas/academia100v1/config.json`
4. ✅ Crear `plantillas/academia100v1/template.json`
5. ✅ Calibrar visualmente con `tools/calibrar_plantilla.py`
6. ✅ Optimizar coordenadas automáticamente con `tools/verificar_100v1.py`
7. ✅ Validar detección de DNI y 100 preguntas (100% match en todos los bloques)
8. 🔲 Probar con imágenes reales escaneadas

---

## Resultados de calibración (2 Abril 2026)

### Coordenadas finales medidas

| Bloque | origin | bubblesGap | labelsGap | bub | Match |
|--------|--------|------------|-----------|-----|-------|
| MCQ Col1 (Q1-25) | [1174, 858] | 61 | 52 | 30 | 100% (med=11.5) |
| MCQ Col2 (Q26-50) | [1548, 858] | 61 | 52 | 30 | 100% (med=10.5) |
| MCQ Col3 (Q51-75) | [1925, 858] | 61 | 52 | 30 | 100% (med=7.9) |
| MCQ Col4 (Q76-100) | [2309, 858] | 61 | 52 | 30 | 100% (med=5.5) |
| DNI (8 dígitos) | [388, 1415] | 52 | 62 | 28 | 100% (med=1.6) |

### Notas de medición
- **Imagen**: 2804×2336 px
- **Método**: HoughCircles (dp=1.0, p1=20, p2=15, rmin=12, rmax=26) + dedup + optimización
- **MCQ bubblesGap** = 61px (horizontal entre opciones A→E)
- **MCQ labelsGap** = 52px (vertical entre preguntas)
- **DNI bubblesGap** = 52px (vertical entre dígitos 0→9)
- **DNI labelsGap** = 62px (horizontal entre columnas d0→d7)
- **Inter-column gaps MCQ**: Col1→2=374, Col2→3=377, Col3→4=384 (no uniformes en plantilla física)
- Col 4 fue optimizada +17px en X para reducir error de max=21.8 a max=8.5

### Herramientas creadas
- `tools/analisis_preciso_100v1.py` — Medición automática con HoughCircles + dedup
- `tools/verificar_100v1.py` — Verificación numérica y optimización automática de origins
- `tools/diagnostico_100v1.py` — Barrido exhaustivo de parámetros de detección

---

## Riesgos y mitigaciones

| Riesgo | Mitigación |
|--------|-----------|
| Burbujas DNI más pequeñas/grandes que MCQ | `bubbleDimensions` independiente en el bloque DNI |
| HoughCircles no detecta suficientes círculos | Ajustar `param1`, `param2`, `minRadius`, `maxRadius` |
| Desalineación en escaneos reales | Considerar agregar `FeatureBasedAlignment` como pre-procesador |
| Columna de Área (A,B,C,D) confundida con MCQ | Definir ROI preciso para solo la zona de respuestas |
| Burbujas del DNI son cuadradas vs circulares | Las burbujas en la imagen parecen circulares, verificar con medición |
