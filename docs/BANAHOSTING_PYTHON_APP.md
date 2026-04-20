# Despliegue en Banahosting (Python App / Passenger)

Guia para ejecutar ZipgradeDetectorIA en hosting compartido sin abrir puertos manualmente.

## Importante: Docker en este escenario

En Banahosting compartido con cPanel + Python App, la aplicacion corre con Passenger y el entorno virtual de cPanel.

- No se ejecuta `docker compose up`.
- No se levanta el stack `zipdetector2026` dentro del hosting compartido.
- Los archivos de la carpeta `docker/` se mantienen para despliegues en VPS u otros servidores con Docker.

Si deseas usar Docker (API + nginx), necesitas un VPS o un servidor donde tengas acceso al daemon Docker.

## 1) Requisitos previos

- Plan Banahosting con **Python App** habilitado (Passenger).
- Python disponible: ideal 3.11 o 3.12.
- Acceso a cPanel y Terminal SSH del hosting.

## 2) Estructura minima que debes subir

Sube el proyecto completo, incluyendo:

- `zipdetector/`
- `src/`
- `plantillas/`
- `requirements.txt`
- `passenger_wsgi.py`

Carpetas de escritura (crear si no existen):

- `uploads/debug`
- `uploads/tools`
- `logs`

## 3) Configurar Python App en cPanel

En cPanel > Setup Python App:

- Application root: carpeta del proyecto (ej. `ZIPEXTRACTOR`)
- Application URL: dominio o subdominio donde publicaras la API
- Application startup file: `app.py`
- Application entry point: `application`

Importante: no se usa `main.py` para arrancar en Passenger.

Nota: en algunos cPanel, si pones `passenger_wsgi.py` como startup file, el panel genera un wrapper recursivo y falla con `RecursionError`. Usar `app.py` evita ese problema.

## 3.1) Variables de entorno recomendadas en cPanel

En **Setup Python App > Environment variables**, agregar estas variables:

| Name | Value | Uso |
|------|-------|-----|
| `OMR_MAX_CONCURRENT` | `1` | Procesa una cartilla pesada a la vez por proceso |
| `OMR_COOLDOWN_SECONDS` | `0.5` | Da un pequeño respiro al CPU entre detecciones |
| `OPENCV_NUM_THREADS` | `1` | Evita que OpenCV use todos los cores del hosting |
| `OPENBLAS_NUM_THREADS` | `1` | Limita hilos internos de librerias numericas |
| `MKL_NUM_THREADS` | `1` | Limita hilos internos de Intel MKL |
| `OMP_NUM_THREADS` | `1` | Limita paralelismo OpenMP |

Estas variables son la forma mas importante de estabilizar la API en Banahosting.

Si tu plan **no permite** usar `.htaccess` con directivas Passenger, no pasa nada: la app seguira funcionando con estas variables internas.

## 4) Instalar dependencias

Dentro del entorno virtual que crea cPanel:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

Si aparece error `metadata-generation-failed` en hosting compartido, usa primero el perfil de dependencias para hosting:

```bash
pip install --upgrade pip setuptools wheel
pip install --only-binary=:all: -r requirements-hosting.txt
```

Notas:

- `--only-binary=:all:` evita compilacion desde codigo fuente en el servidor.
- Si falla, mostrara el paquete exacto sin wheel compatible para tu entorno.
- Para produccion en cPanel, no instales paquetes de testing (`pytest`, `httpx`).

## 5) Verificar que la API levanto

Prueba estos endpoints en tu dominio:

- `/api/salud`
- `/api/plantillas`

Si responden, Passenger ya cargo la app.

## 6) Autenticacion y archivos sensibles

- Si vas a exigir API key, crea `api_keys.json` real (no subas ejemplos con claves reales al repositorio).
- Ajusta permisos para escritura en `uploads/` y `logs/`.

## 7) Rendimiento y optimizacion en hosting compartido

### Recomendaciones de operacion

- Limitar tamano de imagen del lado cliente (ideal <= 4 MB por imagen).
- Usar JPEG comprimido de buena calidad para reducir CPU y latencia.
- Evitar disparar varias detecciones pesadas al mismo tiempo desde el front.
- Si el usuario necesita subir muchas cartillas rapido, enviarlas en cola y mostrar progreso; en shared hosting no conviene procesarlas en paralelo.

### Recomendaciones de aplicacion

- Mantener `preprocesar=false` por defecto y activarlo solo para fotos dificiles.
- Monitorear tiempos de `/api/detectar` y `/api/revisar`.
- Limpiar `uploads/debug` periodicamente (ya existe limpieza interna al arranque y por tarea programada cuando aplica).
- Si notas 100% de CPU, **no aumentes workers**; baja concurrencia con `OMR_MAX_CONCURRENT=1` y `OPENCV_NUM_THREADS=1`.

### Como funciona ahora la proteccion interna

La API ya incorpora estas defensas para hosting compartido:

1. Serializa el trabajo OMR pesado con un semaforo/lock interno.
2. Limita OpenCV y librerias numericas a 1 hilo.
3. Aplica un pequeno cooldown entre detecciones para bajar los picos de CPU.

Esto mejora la estabilidad, pero reduce la concurrencia real. Si necesitas alto volumen sostenido, la recomendacion correcta es migrar a VPS o Docker dedicado.

### Riesgos comunes en shared hosting

- `opencv-python-headless` puede fallar por librerias del sistema no disponibles.
- Timeouts del proveedor en requests de larga duracion.
- Memoria limitada para cargas concurrentes de imagen.
- Passenger puede intentar levantar varios procesos si la aplicacion tarda demasiado bajo carga.

Si alguno de esos limites te afecta, migrar a VPS con Docker es la opcion robusta.

## 8) Checklist rapido antes de publicar

- [ ] Python App configurada con `app.py` y `application`
- [ ] Dependencias instaladas sin errores
- [ ] `GET /api/salud` responde OK
- [ ] `POST /api/detectar` probado con una imagen real
- [ ] `uploads/` y `logs/` con permisos de escritura
- [ ] `api_keys.json` configurado (si aplica)

## 9) Troubleshooting rapido

- Error `ModuleNotFoundError`: reinstalar requirements dentro del venv de cPanel.
- Error al importar OpenCV: revisar compatibilidad del plan/soporte del hosting.
- Error 500 en endpoint: revisar logs de Passenger y `logs/` de la app.
