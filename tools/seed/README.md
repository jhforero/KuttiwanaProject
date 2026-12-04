# Datos semilla: Cartagena (ficticios)

Genera el catálogo de prueba del MVP: proveedores, alojamientos, actividades, tarifas por temporada y disponibilidad.

> **Todos los datos son ficticios.** Los barrios y lugares son reales; los negocios, personas, números de RNT (prefijo `DEMO-`) y precios son inventados.

## Uso

```bash
python tools/seed/generar_catalogo.py                     # valores por defecto
python tools/seed/generar_catalogo.py --desde 2027-03-01 --dias 90 --semilla 7
```

Solo usa la librería estándar de Python. Con la misma semilla genera siempre los mismos archivos (necesario para las evaluaciones del agente, [ADR-0014](../../docs/adr/0014-observabilidad-y-evaluacion-del-agente.md)).

## Salida: `seed/cartagena/`

| Archivo | Contenido |
|---|---|
| `proveedores.json` | 18 proveedores verificados (10 anfitriones, 8 operadores) + 2 de prueba: uno `EN_REVISION` y uno `SUSPENDIDO` |
| `servicios.json` | 15 alojamientos (esenciales) y 15 actividades (opcionales), con tarifas por temporada, política de cancelación, etiquetas y sugerencias de upselling |
| `disponibilidad.json` | Noches libres u ocupadas por alojamiento y cupos por salida de cada actividad. Más ocupación en temporada alta y fines de semana; algunos días sin salidas al mar (mal clima simulado) |
| `temporadas.json` | Temporadas alta, media y baja con sus rangos de fechas |

Los precios están en **centavos de COP** (enteros), como exige el [ADR-0010](../../docs/adr/0010-pagos-plataforma-recaudadora.md).

## Cómo entran al sistema

Estos archivos **no se insertan directamente en la base de datos**. El cargador `cargar_catalogo.py` los envía a la API con los mismos comandos que usaría un proveedor real:

```bash
python3 tools/seed/cargar_catalogo.py            # API en http://localhost:8000
python3 tools/seed/cargar_catalogo.py --api URL  # otra dirección
```

Es idempotente (si algo ya existe, lo salta) y termina con una búsqueda de prueba. Pasos:

1. Registrar proveedor → enviar documentos → verificar (contexto Proveedores).
2. Publicar servicio, tarifas y disponibilidad (contexto Catálogo).

Así se disparan los eventos de dominio y los proyectores llenan el modelo de lectura que consulta el agente ([ADR-0017](../../docs/adr/0017-cqrs-catalogo-y-planificacion.md)). Los dos proveedores de prueba deben quedar **sin servicios publicados**, lo que valida la regla del [ADR-0011](../../docs/adr/0011-verificacion-de-proveedores.md).

## Casos que estos datos permiten probar

- **Upselling por zona:** alojarse en Barú sugiere el plancton bioluminiscente y Playa Blanca; en Getsemaní, el tour gastronómico y el de arte urbano.
- **Fallo en la saga:** salidas al mar sin cupo en días de mal clima → el agente debe ofrecer una alternativa (actividad opcional) sin cancelar el alojamiento.
- **Precios por temporada:** el mismo plan cuesta distinto en enero (alta) que en febrero (media).
- **Presupuesto:** hay alojamientos desde unos $300.000 hasta $1.900.000 por noche en temporada baja.
