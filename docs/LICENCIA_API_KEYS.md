# Licencia y uso de API Keys

Este documento complementa la licencia del repositorio para el uso del servicio API.

## 1) Licencia del codigo

El codigo fuente de este repositorio se distribuye bajo Apache License 2.0.

Archivo oficial de licencia: `LICENSE`.

## 2) API keys y acceso al servicio

Las API keys no transfieren propiedad intelectual ni licencia adicional del codigo.
Las API keys solo otorgan acceso operativo al servicio, segun la configuracion del operador.

## 3) Reglas minimas recomendadas para API keys

- Cada cliente/sistema debe tener su key propia.
- No compartir keys entre instituciones.
- Rotar keys comprometidas de inmediato.
- Registrar limites diarios por key (`limite_diario`).
- Desactivar keys inactivas (`activa: false`).

## 4) Responsabilidad de operador

Quien despliega la API es responsable de:

- custodiar `api_keys.json`
- aplicar rate limiting
- definir politicas de retencion de logs
- cumplir normativa local de datos personales

## 5) Recomendacion legal

Para produccion comercial, publicar ademas:

- Terminos de servicio del API
- Politica de privacidad
- Acuerdo de procesamiento de datos (si aplica)

Este archivo no reemplaza asesoria legal profesional.
