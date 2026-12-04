# ADR-0001: Registrar las decisiones de arquitectura con ADRs

- **Estado:** Aceptada
- **Fecha:** 2026-12-01

## Contexto

Kuttiwana es un proyecto de portafolio cuyo objetivo principal es demostrar **criterio de arquitectura**, no solo código que funciona. Un revisor (reclutador, líder técnico, cliente potencial) necesita entender rápidamente qué se decidió, por qué y qué se sacrificó a cambio.

El código muestra el *qué*. Casi nunca muestra el *por qué* ni las alternativas descartadas.

## Opciones consideradas

1. Documento de arquitectura único y extenso (estilo SAD / TOGAF completo).
2. Wiki externa.
3. **ADRs en Markdown, versionados junto al código.**

## Decisión

Usar ADRs en `docs/adr/`, numerados y con formato MADR simplificado. Cada decisión significativa (difícil de revertir, con impacto en varios módulos o con alternativas reales) lleva su propio ADR.

Los ADRs no se editan para cambiar una decisión. Se crea un ADR nuevo que **reemplaza** al anterior y se actualiza el estado del viejo a "Reemplazada por ADR-XXXX".

## Consecuencias

- ✅ El razonamiento queda junto al código y se revisa en los mismos pull requests.
- ✅ El historial de decisiones cuenta la evolución del sistema, lo cual es valioso como narrativa de portafolio.
- ✅ Es liviano: un ADR toma entre 15 y 30 minutos.
- ⚠️ Exige disciplina: una decisión sin ADR es una decisión invisible.
- ⚠️ No reemplaza los diagramas. Se complementa con diagramas C4 en `docs/architecture/`.
