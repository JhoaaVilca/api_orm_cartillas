---
name: python-cv-omr
description: Optimizes Python OpenCV pipelines for OMR/bubble-sheet detection, morphological preprocessing, contour filtering, and overlay export via cv2.imwrite at native resolution. Use when working on ZipgradeDetectorIA, answer-sheet scanning, or circle detection.
---

# Python CV / OMR (hojas tipo ZipGrade)

## Principios

1. **Resolución**: Miniaturas (<~800 px de lado) destruyen marcas de lápiz y Otsu. Reescalar al menos ~900–1200 px en el lado corto antes de contornos, o usar el escaneo original 200–300 dpi.
2. **Superposiciones**: Guardar con `cv2.imwrite` sobre la imagen BGR a **resolución nativa** y **grosor de trazo proporcional** (`≈0.004–0.005×min(h,w)`). No usar `savefig`/`imshow` para exportar contornos: el reescalado del lienzo **borra** trazos de pocos píxeles.
3. **Hoja multi-columna**: No trocear cada “fila OpenCV” de 5 en 5 en bruto: en la misma banda Y aparecen bloques paralelos (ej. Q1 y Q11). Ordenar por X; si `n % 5 == 0`, partir en grupos de 5; si no, usar huecos grandes en X entre bloques.
4. **Agrupación Y**: Evitar tolerancia fija en píxeles de imagen; usar ε proporcional a la **altura mediana de las burbujas** y comparar contra la **mediana de Y** de la fila en construcción (jitter/perspectiva).
5. **Rendimiento CV**
   - Una sola pasada para área + `boundingRect` + ratio; evitar repetir `boundingRect` por contorno en bucles posteriores.
   - Reutilizar una máscara `uint8` del tamaño de `thresh` para rellenar burbujas en bucle (un `mask.fill(0)` + `drawContours` o `fillPoly`) en lugar de `np.zeros` por opción cuando sea seguro reutilizar.
   - `findContours`: `RETR_EXTERNAL` para burbujas sueltas; `CHAIN_APPROX_SIMPLE` reduce vértices.
6. **Marcas tenues / equis**: Puntuación = tinta + relleno binario + **magnitud de gradiente (Sobel)** en máscara interior y ligeramente dilatada; las cruces tienen poco relleno medio pero mucho borde. Luego **mediana por fila** y márgenes relativo/absoluto sobre scores ajustados.
7. **Umbral OTSU + BINARY_INV**: Validar criterio `max` vs `min` según inversión real del binario.
8. **ML**: La ruta neuronal añade coste de datos; para producción ZipGrade, homografía + rejilla por plantilla suele superar solo contornos en hojas densas.

## Checklist rápido

- [ ] ¿Vistas con `cv2.imwrite` y no matplotlib para trazos?
- [ ] ¿Métricas de contorno calculadas una vez por burbuja?
- [ ] ¿Criterio min/max alineado con BINARY_INV real?
- [ ] ¿Filas en Y con ε según altura mediana + mediana de Y, y troceo en X coherente con columnas (n % 5)?

## Antipatrones

- Depender de `google.colab.files` o Tk en scripts locales sin fallback.
- Silenciar excepciones de UI (`except Exception: pass`) sin alternativa (WinForms/PowerShell o solo fichero de salida).

