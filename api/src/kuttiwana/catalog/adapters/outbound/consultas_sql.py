"""Consultas sobre el modelo de lectura del Catálogo (lado de lectura de CQRS, ADR-0017).

Lectura ligera (ADR-0021): del adaptador al modelo de lectura, sin pasar por entidades de dominio.
"""

from __future__ import annotations

import unicodedata

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from kuttiwana.catalog.application.consultas import (
    ContenidoDeProveedor,
    CriteriosActividad,
    CriteriosAlojamiento,
    FichaVitrina,
    OpcionActividad,
    OpcionAlojamiento,
    Salida,
)
from kuttiwana.shared.errores import ReglaDeNegocioViolada

MAX_NOCHES = 30


def _normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sin_tildes.lower().strip()


def _coincidencias(deseos: tuple[str, ...], ficha: dict) -> tuple[str, ...]:
    """Qué preferencias del viajero aparecen en etiquetas, descripción, zona o tipo del servicio."""
    texto = _normalizar(
        " ".join([*ficha.get("etiquetas", []), ficha.get("descripcion", ""), ficha.get("zona", ""),
                  ficha.get("subtipo", ""), ficha.get("nombre", "")])
    )
    return tuple(d for d in deseos if d.strip() and _normalizar(d) in texto)


def _contenido(ficha: dict) -> ContenidoDeProveedor:
    return ContenidoDeProveedor(ficha["nombre"], ficha["descripcion"], tuple(ficha.get("etiquetas", [])))


class SqlCatalogoConsultas:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def vitrina(self, limite_por_categoria: int = 12) -> list[FichaVitrina]:
        """Servicios visibles para la vitrina de la app: primero los que tienen fotos, luego el más barato."""
        sql = """
            SELECT categoria, ficha FROM (
              SELECT f.categoria, f.ficha,
                     row_number() OVER (
                       PARTITION BY f.categoria
                       ORDER BY (jsonb_array_length(COALESCE(f.ficha -> 'fotos', '[]'::jsonb)) > 0) DESC,
                                f.servicio_id
                     ) AS n
              FROM catalog.lectura_ficha_servicio f
              WHERE f.visible
            ) t
            WHERE n <= :limite
            ORDER BY categoria, n
        """
        filas = (await self._s.execute(text(sql), {"limite": limite_por_categoria})).all()
        return [
            FichaVitrina(
                servicio_id=f.ficha["id"],
                categoria=f.categoria,
                subtipo=f.ficha.get("subtipo", ""),
                nombre=f.ficha["nombre"],
                descripcion=f.ficha.get("descripcion", ""),
                zona=f.ficha.get("zona", ""),
                capacidad=f.ficha.get("capacidad", 1),
                unidad_precio=f.ficha.get("unidad_precio", ""),
                precio_desde_centavos=min(f.ficha["tarifas_centavos"].values()),
                politica_cancelacion=f.ficha.get("politica_cancelacion", ""),
                duracion_horas=(f.ficha.get("detalles") or {}).get("duracion_horas"),
                etiquetas=tuple(f.ficha.get("etiquetas", [])),
                fotos=tuple(f.ficha.get("fotos", [])),
            )
            for f in filas
        ]

    async def buscar_alojamiento(self, c: CriteriosAlojamiento) -> list[OpcionAlojamiento]:
        noches = (c.salida - c.llegada).days
        if noches < 1:
            raise ReglaDeNegocioViolada("La salida debe ser posterior a la llegada")
        if noches > MAX_NOCHES:
            raise ReglaDeNegocioViolada(f"Máximo {MAX_NOCHES} noches por búsqueda")

        filtro_zona = "AND lower(f.zona) LIKE :zona" if c.zona else ""
        sql = f"""
            SELECT f.servicio_id, f.ficha, array_agg(d.temporada ORDER BY d.fecha) AS temporadas
            FROM catalog.lectura_ficha_servicio f
            JOIN catalog.lectura_disponibilidad d
              ON d.servicio_id = f.servicio_id AND d.hora = ''
             AND d.fecha >= :llegada AND d.fecha < :salida AND d.disponible
            WHERE f.categoria = 'alojamiento' AND f.visible AND f.capacidad >= :personas
              AND COALESCE((f.ficha -> 'detalles' ->> 'estancia_minima_noches')::int, 1) <= :noches
              {filtro_zona}
            GROUP BY f.servicio_id, f.ficha
            HAVING count(*) = :noches
        """
        params = {"llegada": c.llegada, "salida": c.salida, "personas": c.personas, "noches": noches}
        if c.zona:
            params["zona"] = f"%{c.zona.lower()}%"
        filas = (await self._s.execute(text(sql), params)).all()

        opciones = []
        for fila in filas:
            ficha = fila.ficha
            total = sum(ficha["tarifas_centavos"][t] for t in fila.temporadas)
            promedio = total // noches
            if c.presupuesto_max_noche_centavos and promedio > c.presupuesto_max_noche_centavos:
                continue
            opciones.append(
                OpcionAlojamiento(
                    servicio_id=fila.servicio_id,
                    proveedor_id=ficha["proveedor_id"],
                    proveedor_rnt=ficha.get("proveedor_rnt") or "",
                    subtipo=ficha["subtipo"],
                    zona=ficha["zona"],
                    capacidad=ficha["capacidad"],
                    noches=noches,
                    precio_referencia_total_centavos=total,
                    precio_referencia_promedio_noche_centavos=promedio,
                    politica_cancelacion=ficha["politica_cancelacion"],
                    coincidencias=_coincidencias(c.preferencias, ficha),
                    sugerencias=tuple(ficha.get("sugerencias", [])),
                    contenido=_contenido(ficha),
                )
            )
        opciones.sort(key=lambda o: (-len(o.coincidencias), o.precio_referencia_promedio_noche_centavos))
        return opciones[: c.limite]

    async def buscar_actividades(self, c: CriteriosActividad) -> list[OpcionActividad]:
        filtro_zona = "AND lower(f.zona) LIKE :zona" if c.zona else ""
        sql = f"""
            SELECT f.servicio_id, f.ficha, min(d.temporada) AS temporada,
                   json_agg(json_build_object('hora', d.hora, 'cupos', d.cupos) ORDER BY d.hora) AS salidas
            FROM catalog.lectura_ficha_servicio f
            JOIN catalog.lectura_disponibilidad d
              ON d.servicio_id = f.servicio_id AND d.hora <> '' AND d.fecha = :fecha AND d.cupos >= :personas
            WHERE f.categoria = 'actividad' AND f.visible
              {filtro_zona}
            GROUP BY f.servicio_id, f.ficha
        """
        params = {"fecha": c.fecha, "personas": c.personas}
        if c.zona:
            params["zona"] = f"%{c.zona.lower()}%"
        filas = (await self._s.execute(text(sql), params)).all()

        opciones = []
        for fila in filas:
            ficha = fila.ficha
            unitario = ficha["tarifas_centavos"][fila.temporada]
            total = unitario * c.personas if ficha["unidad_precio"] == "por_persona" else unitario
            opciones.append(
                OpcionActividad(
                    servicio_id=fila.servicio_id,
                    proveedor_id=ficha["proveedor_id"],
                    proveedor_rnt=ficha.get("proveedor_rnt") or "",
                    subtipo=ficha["subtipo"],
                    zona=ficha["zona"],
                    duracion_horas=ficha["detalles"].get("duracion_horas"),
                    unidad_precio=ficha["unidad_precio"],
                    precio_referencia_unitario_centavos=unitario,
                    precio_referencia_total_centavos=total,
                    politica_cancelacion=ficha["politica_cancelacion"],
                    coincidencias=_coincidencias(c.intereses, ficha),
                    salidas=tuple(Salida(s["hora"], s["cupos"]) for s in fila.salidas),
                    contenido=_contenido(ficha),
                )
            )
        opciones.sort(key=lambda o: (-len(o.coincidencias), o.precio_referencia_total_centavos))
        return opciones[: c.limite]
