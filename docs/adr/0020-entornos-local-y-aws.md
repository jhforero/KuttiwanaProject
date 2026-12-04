# ADR-0020: Entornos: Docker Compose en local, AWS como destino y emulación local de AWS

- **Estado:** Aceptada
- **Fecha:** 2026-12-03
- **Complementa a:** [ADR-0016](0016-backend-y-agente-en-python.md) (que reemplaza la sección de despliegue del ADR-0013)

## Contexto

El autor desarrolla en dos máquinas con Docker (una Mac y un Debian). El objetivo es que el sistema corra completo en local y que, cuando llegue el momento, quede **listo para desplegarse en AWS** sin rediseño.

El ADR-0013 hablaba de "un PaaS de bajo costo", sin elegir proveedor. Ahora el destino es AWS, y se quiere emular localmente sus servicios.

### Emulación de AWS en 2026

LocalStack era la opción obvia, pero cambió su modelo: desde marzo de 2026, acceder a sus versiones recientes requiere una cuenta y un *auth token*, incluso en el plan gratuito (Hobby), tanto en local como en CI. Según reportes de la comunidad, varios servicios que antes eran gratuitos (Cognito, RDS, ECS, entre otros) pasaron a planes pagos. Han surgido alternativas abiertas, como Floci o fakecloud, que no requieren token.

En noviembre de 2026 AWS lanzó **AWS Emulator**, su emulador oficial: corre en la máquina local, no requiere cuenta de AWS ni tiene costo adicional, y las herramientas existentes se redirigen a él con la variable `AWS_ENDPOINT_URL`. En macOS y Windows se ejecuta con Docker. Guarda el estado en memoria y no sirve para pruebas de IAM ni de seguridad.

## Opciones consideradas

1. **Emular toda la infraestructura de AWS en local** (ECS, RDS, etc.): fiel al destino, pero pesado, dependiente del plan del emulador y innecesario para desarrollar.
2. **Solo Docker Compose**, sin emulación: simple, pero el código que usa servicios de AWS (S3, Secrets Manager) no se prueba hasta desplegar.
3. **Docker Compose para lo que corre igual en todas partes + emulador solo para los servicios administrados de AWS que el código usa.**

## Decisión

**Opción 3.** Lo que en AWS es un contenedor o un PostgreSQL, en local también lo es; solo se emulan las APIs de AWS que el código llama directamente.

| Pieza | Local (Docker Compose) | AWS (destino) |
|---|---|---|
| API (FastAPI) | Contenedor | ECS Fargate |
| Worker del agente de voz | Contenedor | ECS Fargate (servicio aparte) |
| Web de proveedores | Contenedor (servidor de desarrollo) | S3 + CloudFront |
| Base de datos | `postgres` + `pgvector` en contenedor | RDS for PostgreSQL |
| Documentos de proveedores | Emulador de S3 | S3 |
| Secretos (llaves de IA, LiveKit) | `.env` local o emulador de Secrets Manager | Secrets Manager |
| Voz (WebRTC) | LiveKit Cloud (o `livekit-server` en contenedor) | LiveKit Cloud |
| IA (STT · LLM · TTS) | APIs en la nube | APIs en la nube |
| App móvil | Expo dev build en emulador o teléfono | Builds de EAS |

- **Emulador preferido: AWS Emulator (oficial)**, por ser de AWS, gratuito y sin cuenta. Al instalarlo se verifica que soporte las operaciones de S3 y Secrets Manager que usa el código; si alguna falta, se usa una alternativa solo para esa pieza.
- **El emulador es intercambiable** (AWS Emulator, LocalStack con token gratuito, Floci…), porque el código solo ve `AWS_ENDPOINT_URL`. Como el estado vive en memoria, un script de arranque crea los buckets y secretos al levantar el entorno.
- **Infraestructura como código con Terraform:** el mismo código describe AWS y puede apuntar al emulador para validar S3 y Secrets Manager.
- **Configuración por entorno** (12-factor): `local`, `aws-dev`. Ningún código distingue entornos con `if`.
- **No se despliega en AWS durante el MVP** (uso personal, sin autenticación: [ADR-0018](0018-sin-autenticacion-en-el-mvp.md)). La meta es que el despliegue sea `terraform apply` + publicar imágenes.

## Consecuencias

- ✅ Todo el sistema corre con `docker compose up` en ambas máquinas.
- ✅ El código de AWS (S3, Secrets Manager) se prueba en local.
- ✅ El paso a AWS es configuración e infraestructura, no código.
- ⚠️ Los emuladores no son 100 % fieles a AWS (permisos IAM, límites). Lo que no se pueda emular se valida en un entorno `aws-dev` real cuando llegue el momento.
- ⚠️ Depender de un emulador concreto es frágil, como mostró el cambio de licencia de LocalStack; por eso queda detrás de configuración.
- ⚠️ El costo de AWS (ECS + RDS + NAT) no es despreciable para un proyecto personal; se estima antes de desplegar.
