"""
Carga el catálogo ficticio de Cartagena en la API de Kuttiwana.

No escribe en la base de datos: usa los mismos comandos que usaría un proveedor real
(registrar → verificar → publicar → registrar disponibilidad). Así se disparan los eventos
de dominio y los proyectores llenan el modelo de lectura que consulta el agente (ADR-0017).

Es idempotente: si algo ya existe, lo salta.

Uso:
    python tools/seed/cargar_catalogo.py [--api http://localhost:8000] [--datos seed/cartagena]
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

ADMIN = "admin:admin-demo"


class Api:
    def __init__(self, base: str) -> None:
        self.base = base.rstrip("/")

    def llamar(self, metodo: str, ruta: str, cuerpo: dict | None = None, actor: str = ADMIN) -> tuple[int, dict]:
        datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
        req = urllib.request.Request(
            self.base + ruta,
            data=datos,
            method=metodo,
            headers={"Content-Type": "application/json", "X-Demo-Actor": actor},
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                texto = r.read().decode() or "{}"
                return r.status, json.loads(texto)
        except urllib.error.HTTPError as e:
            texto = e.read().decode() or "{}"
            try:
                return e.code, json.loads(texto)
            except json.JSONDecodeError:
                return e.code, {"detalle": texto}


def exigir(ok: bool, mensaje: str) -> None:
    if not ok:
        sys.exit(f"✗ {mensaje}")


def cargar_json(carpeta: Path, nombre: str) -> list[dict]:
    return json.loads((carpeta / f"{nombre}.json").read_text(encoding="utf-8"))[nombre]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--api", default="http://localhost:8000")
    p.add_argument("--datos", type=Path, default=Path(__file__).resolve().parents[2] / "seed" / "cartagena")
    args = p.parse_args()
    api = Api(args.api)

    try:
        codigo, _ = api.llamar("GET", "/salud")
    except urllib.error.URLError as e:
        sys.exit(f"✗ No se pudo conectar con la API en {args.api}: {e.reason}")
    exigir(codigo == 200, "La API no responde en /salud")

    # 1. Temporadas -------------------------------------------------------------------
    temporadas = cargar_json(args.datos, "temporadas")
    por_defecto = next(t["id"] for t in temporadas if not t["rangos_mm_dd"])
    codigo, r = api.llamar(
        "PUT",
        "/catalogo/temporadas",
        {
            "temporadas": [
                {"id": t["id"], "nombre": t["nombre"], "rangos": t["rangos_mm_dd"]} for t in temporadas
            ],
            "por_defecto": por_defecto,
        },
    )
    exigir(codigo == 204, f"Temporadas: {r}")
    print(f"✓ Temporadas: {', '.join(t['id'] for t in temporadas)} (por defecto: {por_defecto})")

    # 2. Proveedores ------------------------------------------------------------------
    resumen: dict[str, int] = defaultdict(int)
    for prov in cargar_json(args.datos, "proveedores"):
        codigo, r = api.llamar(
            "POST",
            "/proveedores",
            {
                "id": prov["id"],
                "rol": prov["rol"],
                "nombre": prov["nombre"],
                "tipo_persona": prov["tipo_persona"],
                "rnt": prov["rnt"],
                "documentos": prov["documentos"],
            },
        )
        exigir(codigo in (201, 409), f"Registrar {prov['id']}: {r}")
        _, actual = api.llamar("GET", f"/proveedores/{prov['id']}")
        if prov["estado"] in ("VERIFICADO", "SUSPENDIDO") and actual["estado"] == "REGISTRADO":
            codigo, r = api.llamar("POST", f"/proveedores/{prov['id']}/verificacion")
            exigir(codigo == 200, f"Verificar {prov['id']}: {r}")
            actual = r
        if prov["estado"] == "SUSPENDIDO" and actual["estado"] == "VERIFICADO":
            motivo = prov.get("motivo_suspension") or "Suspensión de prueba"
            codigo, r = api.llamar("POST", f"/proveedores/{prov['id']}/suspension", {"motivo": motivo})
            exigir(codigo == 200, f"Suspender {prov['id']}: {r}")
            actual = r
        resumen[actual["estado"]] += 1
    print("✓ Proveedores: " + ", ".join(f"{n} {e}" for e, n in sorted(resumen.items())))

    # 3. Servicios --------------------------------------------------------------------
    servicios = cargar_json(args.datos, "servicios")
    publicados = en_revision = existentes = 0
    for s in servicios:
        es_alojamiento = s["categoria"] == "alojamiento"
        cuerpo = {
            "id": s["id"],
            "proveedor_id": s["proveedor_id"],
            "categoria": s["categoria"],
            "subtipo": s["subtipo"],
            "nombre": s["nombre"],
            "descripcion": s["descripcion"],
            "zona": s["zona"],
            "capacidad": s["capacidad_personas"] if es_alojamiento else s["cupo_por_salida"],
            "unidad_precio": s["unidad_precio"],
            "tarifas_centavos": {t["temporada"]: t["precio_centavos"] for t in s["tarifas"]},
            "politica_cancelacion": s["politica_cancelacion"],
            "etiquetas": s["etiquetas"],
            "detalles": (
                {"habitaciones": s["habitaciones"], "estancia_minima_noches": s["estancia_minima_noches"]}
                if es_alojamiento
                else {"duracion_horas": s["duracion_horas"], "horarios": s["horarios"]}
            ),
            "sugerencias": s.get("sugerencias", []),
            "fotos": s.get("fotos", []),
        }
        # Publica el propio proveedor, no el administrador (ADR-0018)
        codigo, r = api.llamar("POST", "/catalogo/servicios", cuerpo, actor=f"proveedor:{s['proveedor_id']}")
        exigir(codigo in (201, 409), f"Publicar {s['id']}: {r}")
        if codigo == 409:
            existentes += 1
            # Servicio cargado antes de que existieran las fotos: se le ponen ahora (idempotente)
            if s.get("fotos"):
                codigo, r = api.llamar(
                    "PUT", f"/catalogo/servicios/{s['id']}/fotos", {"fotos": s["fotos"]},
                    actor=f"proveedor:{s['proveedor_id']}",
                )
                exigir(codigo == 200, f"Fotos de {s['id']}: {r}")
        elif r["estado"] == "EN_REVISION":
            en_revision += 1
        else:
            publicados += 1
    print(f"✓ Servicios: {publicados} publicados, {en_revision} en revisión, {existentes} ya existían")

    # 4. Disponibilidad ----------------------------------------------------------------
    por_servicio: dict[str, list[dict]] = defaultdict(list)
    for d in cargar_json(args.datos, "disponibilidad"):
        if "disponible" in d:
            por_servicio[d["servicio_id"]].append({"fecha": d["fecha"], "disponible": d["disponible"]})
        else:
            por_servicio[d["servicio_id"]].append({"fecha": d["fecha"], "hora": d["hora"], "cupos": d["cupos_disponibles"]})
    proveedor_de = {s["id"]: s["proveedor_id"] for s in servicios}
    total = 0
    for servicio_id, entradas in por_servicio.items():
        codigo, r = api.llamar(
            "PUT",
            f"/catalogo/servicios/{servicio_id}/disponibilidad",
            {"entradas": entradas},
            actor=f"proveedor:{proveedor_de[servicio_id]}",
        )
        exigir(codigo == 200, f"Disponibilidad {servicio_id}: {r}")
        total += r["entradas_registradas"]
    print(f"✓ Disponibilidad: {total} entradas en {len(por_servicio)} servicios")

    # 5. Prueba de humo: lo que vería el agente -----------------------------------------
    codigo, r = api.llamar(
        "POST",
        "/herramientas/buscar_alojamiento",
        {"llegada": "2027-02-10", "salida": "2027-02-13", "personas": 2, "preferencias": ["playa"]},
    )
    exigir(codigo == 200, f"buscar_alojamiento: {r}")
    print(f"✓ Prueba: buscar_alojamiento (10–13 feb 2027, 2 personas, playa) → {r['total']} opciones")
    for o in r["opciones"][:3]:
        print(f"    · {o['contenido_de_terceros']['nombre']} ({o['zona']}) — "
              f"${o['precio_referencia_total_cop']:,} COP por {o['noches']} noches".replace(",", "."))


if __name__ == "__main__":
    main()
