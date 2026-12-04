# ADR-0023: Estrategia de ramas: GitFlow

- **Estado:** Aceptada
- **Fecha:** 2026-12-03

## Contexto

El repositorio pasa de documentación a código. Se necesita una convención de ramas que separe lo estable de lo que está en desarrollo, que deje cada cambio revisable en un pull request y que se lea bien en un portafolio (historia ordenada por sprint y por funcionalidad).

## Opciones consideradas

1. **Trunk-based / GitHub Flow:** una rama `main` y ramas cortas de funcionalidad. Es la más simple y la más usada con despliegue continuo.
2. **GitFlow:** `main` + `develop` + ramas de soporte (`feature/`, `release/`, `hotfix/`). Más ceremonia, pero con una separación explícita entre lo integrado y lo liberado, y con versiones identificables.

## Decisión

**GitFlow**, porque el proyecto avanza por sprints con entregas identificables (cada sprint termina en una versión) y se quiere mostrar esa disciplina.

| Rama | Sale de | Entra a | Uso |
|---|---|---|---|
| `main` | — | — | Solo versiones liberadas. Cada merge lleva una etiqueta `vX.Y.Z`. Nunca se trabaja directo |
| `develop` | `main` | — | Integración. Lo que está terminado y revisado, pendiente de liberar |
| `feature/<tema>` | `develop` | `develop` (PR) | Una funcionalidad o un conjunto de documentos |
| `release/<X.Y.Z>` | `develop` | `main` y `develop` | Cierre de un sprint: ajustes finales, versión y notas |
| `hotfix/<X.Y.Z>` | `main` | `main` y `develop` | Corrección urgente sobre una versión liberada |

**Convenciones:**
- Nombres en minúscula y con guiones: `feature/walking-skeleton`, `feature/adr-clean-architecture-e-ia`.
- Todo entra por **pull request**, aunque el autor sea el mismo que revisa: el PR documenta el porqué del cambio.
- Mensajes de commit en español e imperativo ("Agrega ADR de arquitectura de IA").
- **Versionado semántico:** `v0.1.0` = Sprint 0 (arquitectura), `v0.2.0` = Sprint 1 (walking skeleton)…
- Protección de ramas en GitHub para `main` y `develop`: sin push directo, PR obligatorio y CI en verde (cuando exista).

## Consecuencias

- ✅ `main` siempre refleja la última versión liberada; `develop` muestra el trabajo integrado.
- ✅ La historia del repositorio cuenta el proyecto sprint a sprint.
- ⚠️ Más ramas y merges que en trunk-based, con riesgo de que `develop` se aleje de `main` si las versiones se demoran. Se mitiga cerrando cada sprint con un `release/`.
- ⚠️ Si el proyecto pasa a despliegue continuo, conviene reemplazar este ADR por GitHub Flow.
