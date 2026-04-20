# Despliegue con Docker -- ZipgradeDetectorIA

Guia completa para desplegar la API en produccion usando Docker.

---

## Arquitectura del despliegue

```
Internet / LAN del colegio
         |
    [nginx:80/443]          <-- rate limit por IP, HTTPS, headers seguridad
         |
    [api:8100 xN workers]   <-- Gunicorn + UvicornWorker, auth por API key
         |                       validacion de calidad de imagen
         |                       correccion de iluminacion
         |                       alineacion ORB + validacion homografia
         |
    [uploads/ + logs/]       <-- volumenes persistentes en el host
```

nginx actua como reverse proxy y resuelve varios riesgos que la API por si sola no puede cubrir de forma centralizada.

---

## Inicio rapido

```bash
# 1. Configurar API keys
copy api_keys.example.json api_keys.json
# Editar api_keys.json con las keys reales

# 2. Levantar
cd docker
docker compose up -d --build

# 3. Verificar
curl http://localhost:8100/api/salud
```

---

## Riesgos identificados y soluciones aplicadas

### 1. Rate limiting no compartido entre workers

**Riesgo:** El rate limiting en memoria de la API vive dentro de cada proceso Gunicorn. Con varios workers, un cliente podria multiplicar el consumo porque cada worker tiene su propio contador.

**Nota:** en el `docker compose` local del repo se recomienda `GUNICORN_WORKERS=2`. En shared hosting tipo Banahosting no se recomienda subir workers; alli la estrategia correcta es `OMR_MAX_CONCURRENT=1` y `OPENCV_NUM_THREADS=1`.

**Solucion:** nginx aplica rate limiting por IP antes de que el request llegue a la API. Se definen dos zonas:

- `api_por_ip`: 10 req/s con burst de 20 para endpoints livianos (`/api/plantillas`, etc.)
- `omr_pesado`: 3 req/s con burst de 5 para endpoints de deteccion (`/api/detectar`, `/api/calificar`, `/api/revisar`)

El rate limiting de la API por API key sigue funcionando como segunda capa (limite diario por cliente), pero nginx es la barrera principal contra abuso por IP.

### 2. Sin HTTPS

**Riesgo:** Las API keys y las imagenes de cartillas viajan en texto plano. Cualquier intermediario en la red puede interceptar los datos.

**Solucion:** El `default.conf` de nginx incluye un bloque SSL comentado listo para activar. Para habilitarlo:

1. Colocar certificados en `docker/nginx/ssl/`:
   - `fullchain.pem`
   - `privkey.pem`
2. Descomentar el bloque `server { listen 443 ssl ... }` en `default.conf`
3. Opcionalmente, redirigir HTTP a HTTPS

Para certificados gratuitos, usar [Let's Encrypt](https://letsencrypt.org/) con certbot.

### 3. CORS demasiado abierto

**Riesgo:** `allow_origins=["*"]` permite que cualquier dominio consuma la API desde un navegador. Esto es aceptable en desarrollo pero no en produccion.

**Solucion:** En produccion, editar `zipdetector/api/app.py` y reemplazar `"*"` por la lista de dominios autorizados:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://tu-sistema.com", "https://colegio.edu.pe"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["X-API-Key", "Content-Type"],
)
```

### 4. Fuga de memoria por procesamiento OMR

**Riesgo:** OpenCV y numpy pueden consumir mucha RAM al procesar imagenes grandes. Con 4 workers procesando simultaneamente, el servidor podria quedarse sin memoria.

**Solucion aplicada:**

- `docker-compose.yml` limita el contenedor API a 2 GB de RAM y 2 CPUs
- Gunicorn `--max-requests 500` reinicia cada worker despues de 500 requests, liberando cualquier memoria que no se haya recogido
- `--max-requests-jitter 50` evita que todos los workers se reinicien al mismo tiempo

### 5. Acumulacion de archivos en uploads/debug/

**Riesgo:** Cada request a `/api/revisar` genera un PNG. Con 500 cartillas/dia, se acumulan ~15 GB/mes si no se limpian.

**Solucion:** La API ejecuta `limpiar_debug_antiguos()` automaticamente cada 6 horas, eliminando archivos con mas de 14 dias. Configurable en `zipdetector/configuracion.py`:

- `DIAS_RETENCION_DEBUG = 14`
- `INTERVALO_LIMPIEZA_HORAS = 6`

### 6. Sin health checks en Docker

**Riesgo:** Si la API crashea silenciosamente dentro del contenedor, Docker no se entera y sigue enviando trafico a un servicio muerto.

**Solucion:** El Dockerfile incluye un HEALTHCHECK que verifica `/api/salud` cada 30 segundos. El `docker-compose.yml` usa `condition: service_healthy` para que nginx solo arranque cuando la API esta respondiendo.

### 7. Contenedor ejecuta como root

**Riesgo:** Si un atacante explota una vulnerabilidad en la API, tiene acceso root dentro del contenedor.

**Solucion:** El Dockerfile crea un usuario `omr` sin privilegios y lo usa para ejecutar la aplicacion (`USER omr`).

### 8. Archivos estaticos servidos por la API

**Riesgo:** Servir archivos estaticos desde FastAPI es ineficiente -- consume un thread del pool por cada descarga de imagen.

**Solucion:** nginx sirve `/uploads/` directamente desde el volumen montado, sin pasar por la API. El header `Cache-Control: public, immutable` permite que el navegador cachee las imagenes de revision.

---

## Estructura de archivos

```
docker/
|-- Dockerfile              # Imagen Python 3.11 + Gunicorn, usuario no-root
|-- docker-compose.yml      # API (4 workers) + nginx (reverse proxy)
|-- .dockerignore           # Excluye archivos innecesarios del build
|-- .env.example            # Variables de entorno para puertos
|-- DESPLIEGUE.md           # Este archivo
|-- nginx/
    |-- conf.d/
    |   |-- default.conf    # Rate limiting, proxy, SSL (comentado)
    |-- ssl/                # Certificados SSL (fullchain.pem, privkey.pem)
```

---

## Comandos utiles

```bash
# Construir y levantar
cd docker
docker compose up -d --build

# Ver logs en tiempo real
docker compose logs -f

# Solo logs de la API
docker compose logs -f api

# Solo logs de nginx
docker compose logs -f nginx

# Reiniciar la API sin tocar nginx
docker compose restart api

# Detener todo
docker compose down

# Reconstruir solo la API (despues de cambios en codigo)
docker compose up -d --build api

# Ver estado de health checks
docker compose ps

# Entrar al contenedor API (debug)
docker compose exec api bash
```

---

## Configuracion de produccion recomendada

| Parametro | Valor | Donde se configura |
|-----------|-------|--------------------|
| Workers Gunicorn | 4 | `docker/Dockerfile` (CMD) |
| Limite de RAM | 2 GB | `docker/docker-compose.yml` (deploy.resources) |
| Limite de CPU | 2 cores | `docker/docker-compose.yml` (deploy.resources) |
| Rate limit OMR | 3 req/s por IP | `docker/nginx/conf.d/default.conf` |
| Rate limit general | 10 req/s por IP | `docker/nginx/conf.d/default.conf` |
| Max body size | 16 MB | `docker/nginx/conf.d/default.conf` |
| Timeout proxy | 120s | `docker/nginx/conf.d/default.conf` |
| Retencion debug | 14 dias | `zipdetector/configuracion.py` |
| Limite diario por key | Configurable por key | `api_keys.json` |

---

## Escalamiento

Para 200-500 cartillas diarias con un solo servidor, la configuracion por defecto (4 workers, 2 GB RAM) es suficiente. Cada cartilla tarda 1-5 segundos, lo que permite procesar ~1000-3000 cartillas/dia en horario escolar (8 horas).

Si el volumen crece mas alla de 3000 cartillas/dia o necesitas menor latencia:

1. Aumentar workers a `2 * num_cpus + 1` en el Dockerfile
2. Aumentar el limite de RAM proporcionalmente
3. Considerar multiples replicas del servicio detras de un balanceador

---

## Checklist de despliegue

- [ ] Copiar `api_keys.example.json` a `api_keys.json` y configurar keys
- [ ] Verificar que las plantillas estan en `plantillas/`
- [ ] Ejecutar `docker compose up -d --build` desde `docker/`
- [ ] Verificar health check: `curl http://localhost:8100/api/salud`
- [ ] (Opcional) Configurar SSL con certificados en `docker/nginx/ssl/`
- [ ] (Opcional) Configurar CORS con dominios especificos
- [ ] (Opcional) Configurar backup periodico de `logs/`
