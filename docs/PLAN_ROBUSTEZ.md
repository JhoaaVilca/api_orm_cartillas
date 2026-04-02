# Plan de Robustez — OMR para Fotos de Celular en Entorno Web

> **Contexto:** Las imágenes son capturadas por estudiantes/profesores desde celulares integrados a un sistema web. No hay control sobre el ángulo, iluminación, enfoque ni calidad de la cámara. El sistema debe ser lo más preciso posible ante cualquier condición.

---

## 1. Diagnóstico del Pipeline Actual

### Pipeline actual (6 pasos)
```
Imagen (celular) → Grayscale → Resize 1200×1000 → FeatureBasedAlignment (ORB homography)
→ Resize a page_dimensions (2804×2336) → Auto-align (shift horizontal ±10px)
→ Threshold (global + CLAHE + Otsu) → Detección de gaps → Respuesta
```

### Debilidades identificadas

| # | Debilidad | Riesgo | Impacto |
|---|-----------|--------|---------|
| 1 | **No hay validación de calidad** de imagen antes del procesamiento | ALTO | Imágenes borrosas, oscuras o cortadas pasan al pipeline y producen resultados silenciosamente incorrectos |
| 2 | **No hay corrección de iluminación** | ALTO | Sombras parciales, flash desigual, luz de fluorescente crean gradientes de brillo que distorsionan los umbrales |
| 3 | **No hay detección/corrección de rotación** | ALTO | ORB+homography compensa algo, pero rotaciones >15° degradan la alineación severamente |
| 4 | **Auto-align solo horizontal** (±10px, stride 2) | MEDIO | Desplazamientos verticales o shifts >10px no se corrigen |
| 5 | **No hay fallback** si la alineación falla | ALTO | Si ORB no encuentra suficientes matches, el pipeline continúa con imagen mal alineada |
| 6 | **No hay score de confianza** en la detección | ALTO | No se puede diferenciar una detección dudosa de una segura |
| 7 | **Threshold global** puede fallar con iluminación desigual | MEDIO | Una mitad de la hoja clara y otra oscura = falsas detecciones en la zona clara |
| 8 | **No hay detección de perspectiva** (trapecio) | MEDIO | Foto tomada en ángulo produce distorsión trapezoidal que homography solo corrige parcialmente |
| 9 | **Resolución fija** 1200×1000 para processing | BAJO | Imágenes de muy baja resolución pierden detalle; imágenes de alta resolución desperdician información |

---

## 2. Plan de Mejoras — Priorizado por Impacto

### FASE 1: Validación de Entrada y Feedback al Usuario (Prioridad CRÍTICA)

**Objetivo:** Rechazar imágenes irrecuperables ANTES de procesarlas y dar feedback claro al usuario web.

#### 1.1 Detector de Desenfoque (Blur)
- **Técnica:** Varianza del Laplaciano (`cv2.Laplacian(gray, cv2.CV_64F).var()`)
- **Umbral:** Si varianza < 100 → imagen borrosa, rechazar con mensaje
- **Implementación:** Nuevo módulo `src/validators/quality.py`
- **Respuesta API:** `{"ok": false, "error": "imagen_borrosa", "mensaje": "La imagen está desenfocada. Tome la foto más cerca y con mejor enfoque."}`

```python
def evaluar_nitidez(gray_image: np.ndarray) -> tuple[bool, float]:
    """Retorna (es_nitida, score). Score < 100 = borrosa."""
    score = cv2.Laplacian(gray_image, cv2.CV_64F).var()
    return score >= 100, score
```

#### 1.2 Validación de Resolución Mínima
- **Regla:** Dimensión menor debe ser >= 800px (actualmente acepta cualquier cosa)
- **Implementación:** Verificar `min(h, w) >= 800` antes de procesar

#### 1.3 Validación de Aspecto/Proporción
- **Regla:** La proporción ancho/alto de la imagen debe estar dentro de un rango razonable para la plantilla (ej. para academia100v1 horizontal: ratio entre 0.8 y 2.0)
- **Propósito:** Detectar imágenes cortadas, fotos de solo una parte de la hoja

#### 1.4 Validación de Brillo Medio
- **Técnica:** `mean = np.mean(gray)` 
- **Regla:** Si mean < 40 → muy oscura; si mean > 230 → sobreexpuesta
- **Respuesta:** Sugerir ajustar iluminación

#### 1.5 Detección de Cartilla Presente
- **Técnica:** Después de ORB matching, verificar que el número de buenos matches supera un mínimo (ej. 30 matches)
- **Si falla:** `{"error": "cartilla_no_detectada", "mensaje": "No se detectó una cartilla de respuestas en la imagen."}`

**Ubicación:** Nuevo archivo `src/validators/quality.py` llamado desde `single_image.py` y `app.py`

**Resultado para el usuario web:**
```json
{
  "ok": false,
  "error_code": "IMAGEN_BORROSA",
  "mensaje": "La imagen está desenfocada. Acerque el celular y mantenga estable.",
  "sugerencias": [
    "Mantenga el celular paralelo a la hoja",
    "Asegúrese de tener buena iluminación",
    "Evite mover el celular al momento de tomar la foto"
  ]
}
```

---

### FASE 2: Preprocesamiento Adaptativo (Prioridad ALTA)

**Objetivo:** Normalizar la imagen antes de la alineación ORB para maximizar la tasa de éxito.

#### 2.1 Corrección de Iluminación (Shadow Removal)
- **Técnica probada:** Dilatar → Median Blur → Diferencia con original → Normalizar
- **Propósito:** Eliminar sombras parciales, gradientes de luz, reflejos
- **Ubicación:** Nuevo preprocessor `src/processors/IlluminationCorrection.py`

```python
def corregir_iluminacion(gray: np.ndarray) -> np.ndarray:
    """Elimina sombras y normaliza iluminación."""
    # 1. Dilatar para obtener fondo sin texto/marcas
    dilated = cv2.dilate(gray, np.ones((7, 7), np.uint8))
    # 2. Median blur para suavizar fondo
    bg = cv2.medianBlur(dilated, 21)
    # 3. Diferencia = solo las marcas oscuras, sin sombra
    diff = 255 - cv2.absdiff(gray, bg)
    # 4. Normalizar rango completo
    norm = cv2.normalize(diff, None, 0, 255, cv2.NORM_MINMAX)
    return norm
```

- **Cuándo aplicar:** Como primer paso antes de FeatureBasedAlignment
- **Configurable:** Activar/desactivar por plantilla en `config.json`

#### 2.2 Corrección de Rotación (Deskew)
- **Técnica 1 — Hough Lines:**
  ```python
  edges = cv2.Canny(gray, 50, 150)
  lines = cv2.HoughLinesP(edges, 1, np.pi/180, 100, minLineLength=100, maxLineGap=10)
  # Calcular ángulo mediano de líneas horizontales
  # Rotar imagen para corregir
  ```
- **Técnica 2 — minAreaRect:**
  ```python
  coords = np.column_stack(np.where(thresh > 0))
  angle = cv2.minAreaRect(coords)[-1]
  # Corregir ángulo
  ```
- **Límite:** Corregir rotaciones de hasta ±30°. Más allá = rechazar imagen
- **Ubicación:** Nuevo preprocessor `src/processors/Deskew.py`

#### 2.3 Detección y Corrección de Perspectiva
- **Técnica:** Detectar los 4 bordes/esquinas de la cartilla usando contornos
  ```python
  # 1. Threshold adaptativo para binarizar
  # 2. findContours → contorno más grande ≈ la hoja
  # 3. approxPolyDP para obtener 4 esquinas
  # 4. getPerspectiveTransform + warpPerspective
  ```
- **Fallback:** Si no se detectan 4 esquinas claras, continuar con el pipeline normal (ORB)
- **Ubicación:** Nuevo preprocessor `src/processors/PerspectiveCorrection.py`

#### 2.4 Mejora de Contraste Adaptativo
- **Técnica actual:** CLAHE ya se usa en auto_align, pero NO se aplica a la imagen principal antes de detección
- **Mejora:** Aplicar CLAHE con clipLimit adaptativo basado en la distribución del histograma
- **Cuándo:** Después de corrección de iluminación, antes de thresholding

---

### FASE 3: Alineación Robusta (Prioridad ALTA)

**Objetivo:** Que la alineación funcione con fotos tomadas en cualquier ángulo razonable.

#### 3.1 Mejorar FeatureBasedAlignment
- **Aumentar features:** De 2000 a 5000 para imágenes de celular (más features = más robustez)
- **Usar SIFT en vez de ORB** como opción configurable (SIFT es más robusto pero más lento)
- **Filtrado de matches:** Aplicar ratio test de Lowe (descartar matches ambiguos)
  ```python
  matches = bf.knnMatch(desc1, desc2, k=2)
  good = [m for m, n in matches if m.distance < 0.75 * n.distance]
  ```
- **Hacer configurable** en `config.json`:
  ```json
  "alignment": {
    "method": "ORB",        // o "SIFT"
    "max_features": 5000,
    "lowe_ratio": 0.75,
    "min_matches": 30
  }
  ```

#### 3.2 Validación Post-Alineación
- **Verificar calidad de homography:** Calcular reproyección de los 4 corners
  ```python
  corners = np.float32([[0,0],[w,0],[w,h],[0,h]]).reshape(-1,1,2)
  warped = cv2.perspectiveTransform(corners, h)
  # Si las esquinas warped forman un cuadrilátero muy distorsionado → alineación falló
  ```
- **Métricas de calidad:**
  - Número de inliers en RANSAC (> 50% de matches)
  - Determinante de H cercano a 1 (si |det(H)| < 0.1 o > 10 → fallo)
  - Ángulo máximo de distorsión de esquinas < 30°
- **Si falla:** Retornar error con feedback específico al usuario

#### 3.3 Auto-Align Bidireccional
- **Actual:** Solo shift horizontal (izquierda-derecha)
- **Mejora:** Agregar shift vertical con la misma lógica
  - Usar kernel horizontal `cv2.MORPH_RECT(10, 2)` para detectar bordes horizontales
  - Comparar media arriba/abajo del field_block
- **Aumentar max_steps:** De 5 a 10 (o configurable)
- **Reducir stride:** De 2 a 1 para mayor precisión

#### 3.4 Fallback en Cascada para Alineación
```
1. ORB + Homography (rápido, bueno para imágenes similares)
   ↓ (si <30 matches)
2. SIFT + Homography (más lento, más robusto)
   ↓ (si falla)
3. Detección de bordes + Perspective Transform
   ↓ (si falla)
4. Retornar error: "No se pudo alinear la imagen"
```

---

### FASE 4: Detección de Burbujas Mejorada (Prioridad MEDIA)

**Objetivo:** Reducir falsos positivos/negativos en la detección.

#### 4.1 Threshold Adaptativo por Zona
- **Problema:** Un threshold global falla cuando la iluminación no es uniforme
- **Solución:** Aplicar `cv2.adaptiveThreshold()` con `ADAPTIVE_THRESH_GAUSSIAN_C` por cada columna de preguntas
- **Implementación:** En `core.py`, calcular threshold local para cada `field_block` en vez de uno global
  ```python
  # Para cada field_block, extraer la región y calcular su propio threshold
  block_region = img[y:y+h, x:x+w]
  block_thresh = cv2.adaptiveThreshold(
      block_region, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
      cv2.THRESH_BINARY, blockSize=31, C=10
  )
  ```

#### 4.2 Score de Confianza por Pregunta
- **Para cada pregunta detectada, calcular:**
  ```python
  confianza = {
      "gap_absoluto": max_val - second_val,    # ¿Qué tan claro es el ganador?
      "gap_relativo": gap / intensity_range,    # ¿Proporción del gap?
      "intensidad_max": max_val,                # ¿La burbuja más oscura es realmente oscura?
      "score": 0.0-1.0                          # Score normalizado
  }
  ```
- **Niveles de confianza:**
  - `>= 0.8` → ALTA (detección segura)
  - `0.5 - 0.8` → MEDIA (probable correcta, revisar si hay dudas)
  - `< 0.5` → BAJA (poco confiable, marcar para revisión manual)
- **Usar en API:**
  ```json
  {
    "numero": 15,
    "detectada": "B",
    "confianza": 0.92,
    "nivel_confianza": "ALTA"
  }
  ```

#### 4.3 Detección de Multi-Marca Mejorada
- **Actual:** Si 3+ marcas → forzar la más oscura o dejar vacío
- **Mejora:** Diferenciar entre:
  - **Multi-marca real:** 2 burbujas con intensidad similar (diferencia < 15%) → inválida
  - **Marca parcial + ruido:** 1 burbuja muy oscura + 1 más clara (diferencia > 30%) → elegir la más oscura
  - **Borrado parcial:** 1 burbuja claramente marcada + 1 con marca leve de borrador → elegir la más oscura

#### 4.4 Detección de Fila Vacía Mejorada
- **Actual:** Se basa en MIN_GAP y RELATIVE_MIN_GAP
- **Mejora:** Agregar validación por intensidad absoluta
  ```python
  # Si la burbuja más oscura tiene intensidad alta (> 200 en escala invertida de 0-255)
  # → probablemente no hay marca (todo es blanco)
  if max_intensity < UMBRAL_MINIMO_MARCA:
      respuesta = ""  # vacía (nadie marcó)
  ```

---

### FASE 5: API y Experiencia de Usuario Web (Prioridad MEDIA)

**Objetivo:** Dar al sistema web toda la información necesaria para guiar al usuario.

#### 5.1 Respuesta Enriquecida de Calidad
```json
{
  "ok": true,
  "calidad_imagen": {
    "nitidez": 245.3,
    "brillo_medio": 178,
    "contraste": 67.2,
    "rotacion_detectada": 2.3,
    "matches_alineacion": 156,
    "calidad_alineacion": "BUENA",
    "advertencias": []
  },
  "confianza_general": 0.87,
  "respuestas": [...],
  "preguntas_dudosas": [15, 42, 78]
}
```

#### 5.2 Endpoint de Pre-validación
```
POST /api/validar-imagen
```
- **Propósito:** Validar la imagen ANTES de detectar (para preview en la web)
- **Rápido:** Solo calidad + alineación básica, sin detección completa
- **Respuesta:** OK / lista de problemas con sugerencias

#### 5.3 Modo de Detección con Reintentos
- **Configuración por plantilla:** `max_reintentos: 2`
- **Si la primera detección tiene confianza baja:**
  1. Aplicar corrección de iluminación más agresiva
  2. Intentar con threshold diferente
  3. Si aún falla, retornar resultado con advertencia

#### 5.4 Imagen de Revisión Mejorada
- **Actual:** Círculos verdes/rojos
- **Agregar:** 
  - Círculos AMARILLOS para detecciones con confianza BAJA
  - Número de pregunta junto a cada fila
  - Score de confianza general en el header de la imagen
  - Indicador visual de la calidad de la alineación

---

### FASE 6: DNI/Identificación Robusta (Prioridad MEDIA)

#### 6.1 Validación de DNI
- **Actual:** Se lee como cualquier otro field_block
- **Mejora:** Por ser numérico (0-9), aplicar reglas adicionales:
  - Exactamente 1 marca por dígito (no 0, no 2+)
  - Validar contra formato esperado (8 dígitos para DNI peruano)
  - Score de confianza por dígito
  - Si un dígito tiene confianza baja → indicar cuál para revisión manual

#### 6.2 Fallback por OCR
- **Si la detección de burbujas del DNI falla:** Intentar OCR sobre la zona de escritura manual (si existe)
- **Librería:** `pytesseract` o `easyocr` (solo para DNI, no para respuestas MCQ)
- **Prioridad BAJA** — evaluar si es necesario según el formato de la cartilla

---

### FASE 7: Testing y Monitoreo (Prioridad CONTINUA)

#### 7.1 Suite de Tests de Robustez
- **Tests con imágenes sintéticas:**
  - Rotación simulada: 5°, 10°, 15°, 20°, 25°
  - Perspectiva simulada: ligera, moderada, severa
  - Sombra parcial simulada
  - Bajo contraste simulado
  - Desenfoque simulado

```python
def test_rotacion_5_grados():
    img = cargar_test_image()
    rotated = rotar_imagen(img, 5)
    result = detectar(rotated)
    assert result["ok"]
    assert result["correctas"] >= 95  # al menos 95% correcto

def test_sombra_parcial():
    img = cargar_test_image()
    shadowed = agregar_sombra(img, lado="izquierdo", intensidad=0.5)
    result = detectar(shadowed)
    assert result["ok"]
```

#### 7.2 Métricas de Producción
- **Logging por cada detección:**
  - Calidad de imagen (nitidez, brillo, contraste)
  - Calidad de alineación (matches, inliers, determinante H)
  - Confianza de detección por pregunta
  - Tiempo de procesamiento por fase
- **Dashboard (futuro):** Porcentaje de imágenes rechazadas, distribución de confianza, errores más comunes

#### 7.3 Dataset de Entrenamiento
- **Recolectar** imágenes reales de producción (con permiso) para:
  - Calibrar umbrales de calidad
  - Identificar nuevos edge cases
  - Regression testing con imágenes reales

---

## 3. Orden de Implementacion

```
SPRINT 1 (Impacto inmediato) -- COMPLETADO
├── [x] 1.1 Detector de desenfoque (src/validators/quality.py)
├── [x] 1.2 Validacion de resolucion (src/validators/quality.py)
├── [x] 1.4 Validacion de brillo y contraste (src/validators/quality.py)
├── [x] 2.1 Correccion de iluminacion (src/processors/IlluminationCorrection.py)
├── [x] 3.1 Lowe ratio test y min_matches (src/processors/FeatureBasedAlignment.py)
├── [x] 3.2 Validacion post-alineacion: det(H), reproyeccion, inliers
├── [x] 5.1 Feedback calidad en API (calidad_imagen + calidad_alineacion)
└── [x] 7.1 Tests de robustez (tests/test_robustez.py, 20 tests)

SPRINT 2 (Alineacion robusta)  
├── 2.2 Correccion de rotacion (deskew)
├── 3.3 Auto-align bidireccional
├── 1.5 Deteccion de cartilla presente
└── 1.3 Validacion de aspecto/proporcion

SPRINT 3 (Deteccion precisa)
├── 4.1 Threshold adaptativo por zona
├── 4.2 Score de confianza por pregunta
├── 4.3 Multi-marca mejorada
└── 4.4 Deteccion de fila vacia mejorada

SPRINT 4 (Experiencia web)
├── 5.2 Endpoint de pre-validacion
├── 5.4 Imagen de revision mejorada (circulos amarillos, confianza)
└── 6.1 Validacion de DNI

SPRINT 5 (Avanzado)
├── 2.3 Correccion de perspectiva
├── 3.4 Fallback en cascada
├── 5.3 Modo de reintentos
└── 7.1 Suite de tests de robustez extendida

CONTINUO
├── 7.2 Metricas de produccion
└── 7.3 Dataset de entrenamiento
```

---

## 4. Archivos Creados/Modificados

### Archivos creados (Sprint 1)
| Archivo | Proposito | Estado |
|---------|-----------|--------|
| `src/validators/__init__.py` | Package de validadores | Hecho |
| `src/validators/quality.py` | Validacion de calidad (nitidez, brillo, contraste, resolucion) | Hecho |
| `src/processors/IlluminationCorrection.py` | Correccion de sombras e iluminacion | Hecho |
| `tests/test_robustez.py` | Tests de calidad, iluminacion, pipeline, imagenes degradadas (20 tests) | Hecho |

### Archivos por crear (Sprints futuros)
| Archivo | Proposito |
|---------|-----------|
| `src/processors/Deskew.py` | Deteccion y correccion de rotacion |
| `src/processors/PerspectiveCorrection.py` | Correccion de perspectiva trapezoidal |

### Archivos modificados (Sprint 1)
| Archivo | Cambio | Estado |
|---------|--------|--------|
| `src/single_image.py` | Validacion calidad antes de preprocessors, extraccion calidad alineacion | Hecho |
| `src/processors/FeatureBasedAlignment.py` | Lowe ratio test, min_matches, validacion post-alineacion (det H, reproyeccion, inliers) | Hecho |
| `zipdetector/api/app.py` | Calidad en respuestas de todos los endpoints POST | Hecho |
| `zipdetector/api/modelos.py` | CalidadImagenResponse, calidad_imagen/calidad_alineacion en responses | Hecho |

### Archivos por modificar (Sprints futuros)
| Archivo | Cambio |
|---------|--------|
| `src/core.py` | Threshold adaptativo por zona, score de confianza, auto-align bidireccional |
| `zipdetector/api/app.py` | Endpoint `/api/validar-imagen` |
| `zipdetector/api/imagen_revision.py` | Circulos amarillos, indicadores de confianza |
| `src/schemas/config_schema.py` | Nuevos campos de configuracion |

---

## 5. Resumen de Riesgos por Escenario

| Escenario | Estado Actual | Despues del Plan |
|-----------|---------------|-----------------|
| Foto borrosa | **RESUELTO** (Sprint 1): Rechazada con `calidad_imagen.error_bloqueante` | -- |
| Sombra parcial | **RESUELTO** (Sprint 1): `IlluminationCorrection` disponible como preprocessor | Activar en templates que lo necesiten |
| Mala iluminacion (oscura/clara) | **RESUELTO** (Sprint 1): Advertencia o rechazo segun severidad | -- |
| Resolucion baja | **RESUELTO** (Sprint 1): Advertencia (<600px) o rechazo (<400px) | -- |
| Alineacion fallida | **RESUELTO** (Sprint 1): Validacion homografia, retorna original si falla | -- |
| Foto rotada ~10° | ORB compensa parcialmente | Deskew + ORB = correccion completa (Sprint 2) |
| Foto rotada >20° | Fallo silencioso probable | Detectada y rechazada con mensaje (Sprint 2) |
| Foto en angulo (perspectiva) | ORB + homography parcialmente | Correccion de perspectiva dedicada (Sprint 5) |
| Marca parcial (borron) | Multi-marca o falso positivo | Score de confianza + deteccion mejorada (Sprint 3) |
| Estudiante no marco nada | Funciona correctamente | Sin cambio |
| Cartilla cortada en la foto | Procesada, resultados parciales | Rechazada (aspecto/features, Sprint 2) |
| Flash del celular (reflejo) | Zona blanca → falsas vacías | Corrección de iluminación mitiga parcialmente |

---

## 6. Notas Técnicas

### Rendimiento
- Shadow removal agrega ~50ms por imagen (aceptable)
- Deskew con Hough Lines agrega ~30ms
- SIFT (si se usa) agrega ~200ms vs ORB ~50ms → usar como fallback
- Validación de calidad agrega ~10ms (muy rápido)
- **Tiempo total estimado:** De ~400ms actual a ~600ms con todas las mejoras

### Dependencias Nuevas
- No se requieren nuevas dependencias para las fases 1-4 (todo es OpenCV nativo)
- Fase 6.2 (OCR fallback): `pytesseract` o `easyocr` — OPCIONAL

### Compatibilidad
- Todas las mejoras son **opt-in** por plantilla vía `config.json`
- Las plantillas existentes (cartilla30, cartilla100) no se ven afectadas
- Los tests existentes deben seguir pasando sin cambios
