"""
Genera el catálogo ficticio de Cartagena para el MVP de Kuttiwana.

Salida (JSON, independiente del esquema de base de datos):
    seed/cartagena/proveedores.json
    seed/cartagena/servicios.json
    seed/cartagena/disponibilidad.json
    seed/cartagena/temporadas.json

Los datos se cargan al sistema a través de los comandos de la API
(registrar proveedor → verificar → publicar servicio), no con INSERT directos,
para que los eventos de dominio alimenten los modelos de lectura (ADR-0017).

TODOS LOS DATOS SON FICTICIOS. Los barrios y lugares son reales; los negocios,
personas, números de RNT y precios son inventados.

Uso:
    python generar_catalogo.py [--semilla 42] [--dias 120] [--desde 2027-01-05] [--salida ../../seed/cartagena]
"""

from __future__ import annotations

import argparse
import json
import random
from datetime import date, timedelta
from pathlib import Path

DESTINO = {"id": "dest-cartagena", "nombre": "Cartagena de Indias", "departamento": "Bolívar"}

# --------------------------------------------------------------------------------------
# Temporadas (multiplicador sobre la tarifa base)
# --------------------------------------------------------------------------------------
TEMPORADAS = [
    {"id": "alta", "nombre": "Temporada alta", "multiplicador": 1.45,
     "rangos": [("12-15", "01-15"), ("03-28", "04-05"), ("06-15", "07-15")]},
    {"id": "media", "nombre": "Temporada media", "multiplicador": 1.15,
     "rangos": [("01-16", "02-28"), ("07-16", "08-31"), ("10-01", "10-15")]},
    {"id": "baja", "nombre": "Temporada baja", "multiplicador": 1.0, "rangos": []},  # todo lo demás
]


def temporada_de(dia: date) -> str:
    md = dia.strftime("%m-%d")
    for t in TEMPORADAS:
        for ini, fin in t["rangos"]:
            if ini <= fin and ini <= md <= fin:
                return t["id"]
            if ini > fin and (md >= ini or md <= fin):  # cruza fin de año
                return t["id"]
    return "baja"


# --------------------------------------------------------------------------------------
# Proveedores ficticios
# --------------------------------------------------------------------------------------
ANFITRIONES = [
    ("Marta Lucía Herrera", "persona"),
    ("Casa Bahía S.A.S.", "empresa"),
    ("Jorge Eliécer Pájaro", "persona"),
    ("Hospedajes Getsemaní S.A.S.", "empresa"),
    ("Rosa Elvira Caraballo", "persona"),
    ("Inversiones Mar de Barú S.A.S.", "empresa"),
    ("Alberto Julio Marrugo", "persona"),
    ("Isleños del Rosario S.A.S.", "empresa"),
    ("Carmen Alicia Berrío", "persona"),
    ("Refugio Tierra Bomba S.A.S.", "empresa"),
]

OPERADORES = [
    ("Náutica Bocachica S.A.S.", "empresa", ["lancha", "velero", "pesca"]),
    ("Buzos del Caribe S.A.S.", "empresa", ["buceo", "snorkel"]),
    ("Ruta Amurallada Tours", "empresa", ["tour_a_pie", "historia"]),
    ("Sabores de Getsemaní", "empresa", ["gastronomia"]),
    ("Kayak Manglar La Boquilla", "asociacion", ["naturaleza"]),
    ("Expediciones Barú S.A.S.", "empresa", ["naturaleza", "lancha"]),
    ("Chivas del Corralito S.A.S.", "empresa", ["fiesta"]),
    ("Totumo Aventura", "empresa", ["naturaleza"]),
]

# --------------------------------------------------------------------------------------
# Servicios curados a mano (la variedad viene de aquí; el azar solo ajusta detalles)
# precio_base_cop: precio en temporada baja, en pesos (se guarda en centavos)
# --------------------------------------------------------------------------------------
ALOJAMIENTOS = [
    # (anfitrión idx, nombre, subtipo, zona, capacidad, habitaciones, precio_base_noche, etiquetas, descripción)
    (0, "Casa Colonial del Cabrero", "casa", "Centro Histórico", 8, 4, 1_450_000,
     ["piscina", "patio colonial", "familias", "cerca de restaurantes"],
     "Casa colonial restaurada a dos cuadras de la muralla, con patio interior, piscina pequeña y cuatro habitaciones con aire acondicionado. Ideal para familias o grupos que quieren caminar a todo."),
    (1, "Apartamento Bocagrande Frente al Mar", "apartamento", "Bocagrande", 4, 2, 520_000,
     ["vista al mar", "playa", "parejas", "piscina del edificio"],
     "Apartamento en piso 18 con balcón y vista al mar, a pasos de la playa de Bocagrande. Piscina y gimnasio en el edificio. Cómodo para parejas o familias pequeñas."),
    (1, "Estudio Castillogrande", "apartamento", "Castillogrande", 2, 1, 330_000,
     ["tranquilo", "parejas", "vista a la bahía"],
     "Estudio tranquilo con vista a la bahía, en una zona residencial y silenciosa. Perfecto para parejas que quieren descansar cerca de la ciudad."),
    (2, "Casa Manga Republicana", "casa", "Manga", 6, 3, 680_000,
     ["arquitectura republicana", "familias", "tranquilo", "terraza"],
     "Casa de estilo republicano en el barrio Manga, con terraza y tres habitaciones. Zona tranquila, a diez minutos del Centro Histórico."),
    (3, "Hostal Boutique Trinidad", "hostal", "Getsemaní", 2, 1, 260_000,
     ["vida nocturna", "arte urbano", "parejas", "presupuesto ajustado"],
     "Habitación privada en hostal boutique frente a la Plaza de la Trinidad, el corazón de Getsemaní. Arte urbano, música y restaurantes en la puerta."),
    (3, "Casa Getsemaní con Rooftop", "casa", "Getsemaní", 10, 5, 1_900_000,
     ["grupos", "rooftop", "piscina", "vida nocturna"],
     "Casa para grupos con rooftop, jacuzzi y cinco habitaciones en Getsemaní. Pensada para celebraciones y grupos de amigos."),
    (4, "Cabaña La Boquilla", "cabana", "La Boquilla", 4, 2, 390_000,
     ["frente al mar", "pescadores", "naturaleza", "manglares"],
     "Cabaña sencilla frente al mar en La Boquilla, comunidad de pescadores al norte de la ciudad. Cerca de los manglares y del kayak al atardecer."),
    (5, "Casa de Playa en Barú", "casa", "Barú", 8, 4, 1_250_000,
     ["playa privada", "familias", "desconexión", "plancton"],
     "Casa de playa con acceso directo al mar en Barú, a una hora por tierra de Cartagena. Aguas tranquilas, hamacas y noches de plancton bioluminiscente."),
    (5, "Glamping Barú", "glamping", "Barú", 2, 1, 450_000,
     ["parejas", "romántico", "naturaleza", "playa"],
     "Carpa de lujo con cama doble y baño privado a pocos metros del mar en Barú. Para parejas que buscan una experiencia distinta."),
    (6, "Apartamento Marbella", "apartamento", "Marbella", 5, 2, 410_000,
     ["playa", "cerca del aeropuerto", "familias"],
     "Apartamento a una cuadra de la playa de Marbella, entre el aeropuerto y el Centro Histórico. Práctico para llegadas tarde o salidas temprano."),
    (7, "Casa Isla del Rosario", "casa", "Islas del Rosario", 6, 3, 1_600_000,
     ["isla privada", "snorkel", "desconexión", "lancha incluida al llegar"],
     "Casa en una isla del archipiélago del Rosario, rodeada de arrecife. Se llega en lancha; perfecta para desconectarse, hacer snorkel y ver el atardecer."),
    (8, "Apartamento Crespo", "apartamento", "Crespo", 4, 2, 300_000,
     ["presupuesto ajustado", "cerca del aeropuerto", "barrio local"],
     "Apartamento sencillo y cómodo en Crespo, barrio local cerca del aeropuerto y de la playa. Buena opción para presupuestos ajustados."),
    (9, "Cabañas Tierra Bomba", "cabana", "Tierra Bomba", 4, 2, 480_000,
     ["isla", "playa", "cerca de la ciudad", "tranquilo"],
     "Cabaña en la isla de Tierra Bomba, a quince minutos en lancha desde la ciudad. Playa tranquila con vista al skyline de Bocagrande."),
    (0, "Casa San Diego", "casa", "San Diego", 6, 3, 1_150_000,
     ["patio colonial", "tranquilo", "gastronomía", "parejas"],
     "Casa colonial en San Diego, la zona más tranquila de la ciudad amurallada, rodeada de cafés y restaurantes. Patio con fuente y tres habitaciones."),
    (2, "Finca Turbaco", "finca", "Turbaco", 12, 6, 950_000,
     ["grupos", "piscina", "naturaleza", "clima fresco"],
     "Finca con piscina y zonas verdes en Turbaco, a 30 minutos de Cartagena. Clima más fresco, ideal para grupos grandes y familias."),
]

ACTIVIDADES = [
    # (operador idx, nombre, subtipo, zona, duración_h, cupo, unidad, precio_base, horarios, etiquetas, descripción)
    (0, "Lancha privada a Islas del Rosario", "lancha", "Islas del Rosario", 8, 10, "por_grupo", 1_800_000,
     ["08:00"], ["privado", "islas", "snorkel", "familias", "grupos"],
     "Día completo en lancha privada por las Islas del Rosario: paradas para nadar, snorkel en arrecife y almuerzo de pescado frito en la isla. Salida desde el muelle de La Bodeguita."),
    (5, "Tour compartido Islas del Rosario y Playa Blanca", "lancha", "Islas del Rosario", 8, 30, "por_persona", 220_000,
     ["08:30"], ["compartido", "islas", "playa", "presupuesto ajustado"],
     "Recorrido en lancha compartida por las Islas del Rosario con parada en Playa Blanca, en Barú. Incluye almuerzo típico. La opción más económica para conocer las islas."),
    (1, "Bautizo de buceo en Islas del Rosario", "buceo", "Islas del Rosario", 6, 6, "por_persona", 480_000,
     ["08:00"], ["buceo", "aventura", "sin experiencia", "islas"],
     "Primera inmersión con instructor certificado en el Parque Nacional Corales del Rosario. No necesitas experiencia; incluye equipo y transporte en lancha."),
    (1, "Snorkel en arrecife", "snorkel", "Islas del Rosario", 3, 12, "por_persona", 160_000,
     ["09:00", "13:00"], ["snorkel", "familias", "niños", "islas"],
     "Sesión guiada de snorkel en un arrecife poco profundo del archipiélago. Apta para niños y personas que no nadan muy bien, con chaleco."),
    (2, "Tour a pie por la Ciudad Amurallada", "tour_a_pie", "Centro Histórico", 3, 15, "por_persona", 90_000,
     ["08:00", "16:00"], ["historia", "cultura", "caminar", "primera vez"],
     "Recorrido guiado por plazas, balcones e iglesias de la ciudad amurallada, con historias de la colonia, los piratas y la independencia."),
    (2, "Castillo San Felipe de Barajas", "historia", "San Lázaro", 2, 20, "por_persona", 110_000,
     ["09:00", "14:00"], ["historia", "fortificaciones", "fotografía"],
     "Visita guiada a la fortaleza más grande construida por los españoles en América, con sus túneles y vistas de la ciudad. Incluye entrada."),
    (3, "Tour gastronómico por Getsemaní", "gastronomia", "Getsemaní", 3, 10, "por_persona", 190_000,
     ["11:00", "17:00"], ["comida", "cultura", "caminar", "local"],
     "Recorrido a pie probando arepa de huevo, carimañola, ceviche, frutas tropicales y raspao, mientras conoces el arte urbano de Getsemaní."),
    (3, "Clase de cocina caribeña", "gastronomia", "Getsemaní", 4, 8, "por_persona", 260_000,
     ["10:00"], ["comida", "experiencia", "parejas", "lluvia"],
     "Visita al mercado de Bazurto y clase práctica para cocinar arroz con coco, pescado frito y patacones con una cocinera local. Buen plan si llueve."),
    (0, "Atardecer en velero por la bahía", "velero", "Bahía de Cartagena", 2, 12, "por_persona", 230_000,
     ["17:00"], ["romántico", "parejas", "atardecer", "relajado"],
     "Paseo en velero por la bahía al atardecer, con vista a la ciudad amurallada y a Bocagrande. Incluye una bebida."),
    (4, "Kayak por los manglares de La Boquilla", "naturaleza", "La Boquilla", 3, 10, "por_persona", 120_000,
     ["06:00", "16:00"], ["naturaleza", "aves", "comunidad local", "atardecer"],
     "Recorrido en kayak o canoa por los túneles de manglar con guías de la comunidad de La Boquilla. Se ven aves, cangrejos y la pesca artesanal."),
    (6, "Chiva rumbera", "fiesta", "Bocagrande", 4, 40, "por_persona", 85_000,
     ["20:00"], ["fiesta", "grupos", "noche", "música"],
     "Recorrido nocturno por la ciudad en un bus tradicional decorado, con música en vivo y parada en una discoteca. Plan para grupos con ganas de fiesta."),
    (7, "Volcán del Totumo", "naturaleza", "Santa Catalina", 6, 20, "por_persona", 150_000,
     ["08:00"], ["aventura", "naturaleza", "diferente", "fotografía"],
     "Excursión al volcán de lodo del Totumo para flotar en el barro, seguida de un baño en la ciénaga. Incluye transporte desde Cartagena."),
    (5, "Plancton bioluminiscente en Barú", "naturaleza", "Barú", 2, 12, "por_persona", 140_000,
     ["19:30"], ["noche", "naturaleza", "romántico", "barú"],
     "Salida nocturna en lancha pequeña para nadar entre plancton que brilla en el agua. Solo se ve en noches oscuras; ideal si te quedas en Barú."),
    (2, "Tour de arte urbano en Getsemaní", "tour_a_pie", "Getsemaní", 2, 15, "por_persona", 70_000,
     ["10:00", "16:00"], ["arte", "cultura", "fotografía", "caminar"],
     "Recorrido por los murales y grafitis de Getsemaní con un artista local que explica las historias del barrio."),
    (0, "Pesca artesanal al amanecer", "pesca", "Bahía de Cartagena", 4, 6, "por_grupo", 650_000,
     ["05:30"], ["pesca", "amanecer", "privado", "experiencia local"],
     "Salida con pescadores locales al amanecer para pescar con técnicas artesanales. Si tienes suerte, el almuerzo es lo que pesques."),
]

POLITICAS = ["flexible", "moderada", "estricta"]

# Combinaciones que el agente puede sugerir (upselling, H3): servicio → extras relacionados
AFINIDADES = {
    "Barú": ["Plancton bioluminiscente en Barú", "Tour compartido Islas del Rosario y Playa Blanca"],
    "Islas del Rosario": ["Snorkel en arrecife", "Bautizo de buceo en Islas del Rosario"],
    "Getsemaní": ["Tour gastronómico por Getsemaní", "Tour de arte urbano en Getsemaní", "Chiva rumbera"],
    "Centro Histórico": ["Tour a pie por la Ciudad Amurallada", "Atardecer en velero por la bahía"],
    "San Diego": ["Tour a pie por la Ciudad Amurallada", "Clase de cocina caribeña"],
    "La Boquilla": ["Kayak por los manglares de La Boquilla"],
}


def centavos(pesos: int) -> int:
    return pesos * 100


def redondear_mil(pesos: float) -> int:
    return int(round(pesos / 1000.0)) * 1000


def rnt_ficticio(rng: random.Random) -> str:
    # Prefijo DEMO para que nunca se confunda con un RNT real.
    return f"DEMO-{rng.randint(10000, 99999)}"


def generar(semilla: int, desde: date, dias: int) -> dict:
    rng = random.Random(semilla)

    # ---------------- Proveedores ----------------
    proveedores = []
    for i, (nombre, tipo_persona) in enumerate(ANFITRIONES):
        proveedores.append({
            "id": f"prov-anf-{i + 1:02d}",
            "rol": "anfitrion",
            "nombre": nombre,
            "tipo_persona": tipo_persona,
            "rnt": rnt_ficticio(rng),
            "estado": "VERIFICADO",
            "documentos": ["rnt", "identificacion", "autorizacion_propiedad_horizontal"],
            "cuenta_dispersion": {"banco": "Banco Demo", "numero": f"DEMO-{rng.randint(1000000, 9999999)}"},
        })
    for i, (nombre, tipo_persona, _) in enumerate(OPERADORES):
        docs = ["rnt", "identificacion"]
        if i in (0, 1, 5):  # operan embarcaciones
            docs += ["permiso_embarcacion", "poliza_seguro"]
        proveedores.append({
            "id": f"prov-ope-{i + 1:02d}",
            "rol": "operador_actividades",
            "nombre": nombre,
            "tipo_persona": tipo_persona,
            "rnt": rnt_ficticio(rng),
            "estado": "VERIFICADO",
            "documentos": docs,
            "cuenta_dispersion": {"banco": "Banco Demo", "numero": f"DEMO-{rng.randint(1000000, 9999999)}"},
        })

    # Casos de borde para probar la verificación (ADR-0011): sin servicios publicables
    proveedores.append({
        "id": "prov-anf-99", "rol": "anfitrion", "nombre": "Hospedaje Pendiente (prueba)",
        "tipo_persona": "persona", "rnt": rnt_ficticio(rng), "estado": "EN_REVISION",
        "documentos": ["rnt"], "cuenta_dispersion": None,
    })
    proveedores.append({
        "id": "prov-ope-99", "rol": "operador_actividades", "nombre": "Lanchas Vencidas (prueba)",
        "tipo_persona": "empresa", "rnt": rnt_ficticio(rng), "estado": "SUSPENDIDO",
        "motivo_suspension": "RNT vencido", "documentos": ["rnt", "identificacion", "permiso_embarcacion"],
        "cuenta_dispersion": None,
    })

    # ---------------- Servicios ----------------
    servicios = []
    for i, (anf, nombre, subtipo, zona, cap, hab, precio, etiquetas, desc) in enumerate(ALOJAMIENTOS):
        servicios.append({
            "id": f"srv-alo-{i + 1:02d}",
            "proveedor_id": f"prov-anf-{anf + 1:02d}",
            "destino_id": DESTINO["id"],
            "categoria": "alojamiento",
            "esencial": True,
            "subtipo": subtipo,
            "nombre": nombre,
            "descripcion": desc,
            "zona": zona,
            "capacidad_personas": cap,
            "habitaciones": hab,
            "estancia_minima_noches": rng.choice([1, 2, 2, 3]),
            "unidad_precio": "por_noche",
            "tarifas": [
                {"temporada": t["id"], "precio_centavos": centavos(redondear_mil(precio * t["multiplicador"]))}
                for t in TEMPORADAS
            ],
            "politica_cancelacion": rng.choice(POLITICAS),
            "etiquetas": etiquetas,
            "fotos": [f"placeholder://alojamiento/{i + 1:02d}/{n}" for n in range(1, 4)],
            "sugerencias": AFINIDADES.get(zona, []),
        })
    for i, (ope, nombre, subtipo, zona, dur, cupo, unidad, precio, horarios, etiquetas, desc) in enumerate(ACTIVIDADES):
        servicios.append({
            "id": f"srv-act-{i + 1:02d}",
            "proveedor_id": f"prov-ope-{ope + 1:02d}",
            "destino_id": DESTINO["id"],
            "categoria": "actividad",
            "esencial": False,
            "subtipo": subtipo,
            "nombre": nombre,
            "descripcion": desc,
            "zona": zona,
            "duracion_horas": dur,
            "cupo_por_salida": cupo,
            "horarios": horarios,
            "unidad_precio": unidad,
            "tarifas": [
                {"temporada": t["id"], "precio_centavos": centavos(redondear_mil(precio * (1 + (t["multiplicador"] - 1) / 2)))}
                for t in TEMPORADAS
            ],
            "politica_cancelacion": rng.choice(POLITICAS),
            "etiquetas": etiquetas,
            "fotos": [f"placeholder://actividad/{i + 1:02d}/{n}" for n in range(1, 4)],
        })

    # Resolver sugerencias por nombre → id
    por_nombre = {s["nombre"]: s["id"] for s in servicios}
    for s in servicios:
        if "sugerencias" in s:
            s["sugerencias"] = [por_nombre[n] for n in s["sugerencias"]]

    # ---------------- Disponibilidad ----------------
    # Alojamientos: noche libre / ocupada. Más ocupación en temporada alta y fines de semana.
    # Actividades: cupos restantes por salida. Algunos días sin salida (mal clima simulado).
    disponibilidad = []
    for d in range(dias):
        dia = desde + timedelta(days=d)
        temp = temporada_de(dia)
        finde = dia.weekday() >= 4
        prob_ocupado = {"alta": 0.55, "media": 0.30, "baja": 0.15}[temp] + (0.15 if finde else 0)
        clima_malo = rng.random() < 0.05  # día sin salidas al mar

        for s in servicios:
            if s["categoria"] == "alojamiento":
                disponibilidad.append({
                    "servicio_id": s["id"], "fecha": dia.isoformat(), "temporada": temp,
                    "disponible": rng.random() >= prob_ocupado,
                })
            else:
                al_mar = s["subtipo"] in ("lancha", "buceo", "snorkel", "velero", "pesca") or "Barú" in s["zona"]
                for h in s["horarios"]:
                    if clima_malo and al_mar:
                        cupos = 0
                    else:
                        ocupados = int(s["cupo_por_salida"] * min(0.95, prob_ocupado + rng.uniform(-0.1, 0.2)))
                        cupos = max(0, s["cupo_por_salida"] - ocupados)
                    disponibilidad.append({
                        "servicio_id": s["id"], "fecha": dia.isoformat(), "hora": h,
                        "temporada": temp, "cupos_disponibles": cupos,
                    })

    temporadas = [
        {"id": t["id"], "nombre": t["nombre"], "multiplicador_alojamiento": t["multiplicador"],
         "rangos_mm_dd": [{"desde": a, "hasta": b} for a, b in t["rangos"]]}
        for t in TEMPORADAS
    ]

    meta = {
        "destino": DESTINO,
        "semilla": semilla,
        "desde": desde.isoformat(),
        "dias": dias,
        "aviso": "Datos ficticios para el MVP de Kuttiwana. Lugares reales; negocios, personas, RNT y precios inventados.",
    }
    return {"meta": meta, "proveedores": proveedores, "servicios": servicios,
            "disponibilidad": disponibilidad, "temporadas": temporadas}


def escribir(datos: dict, salida: Path) -> None:
    salida.mkdir(parents=True, exist_ok=True)
    for nombre in ("proveedores", "servicios", "disponibilidad", "temporadas"):
        contenido = {"meta": datos["meta"], nombre: datos[nombre]}
        (salida / f"{nombre}.json").write_text(json.dumps(contenido, ensure_ascii=False, indent=2), encoding="utf-8")


def validar(datos: dict) -> list[str]:
    """Reglas mínimas de coherencia; el cargador las vuelve a validar contra la API."""
    errores = []
    ids_prov = {p["id"]: p for p in datos["proveedores"]}
    for s in datos["servicios"]:
        prov = ids_prov.get(s["proveedor_id"])
        if not prov:
            errores.append(f"{s['id']}: proveedor inexistente")
        elif prov["estado"] != "VERIFICADO":
            errores.append(f"{s['id']}: proveedor no verificado")
        if s["categoria"] == "alojamiento" and prov and prov["rol"] != "anfitrion":
            errores.append(f"{s['id']}: alojamiento de un proveedor que no es anfitrión")
        if s["categoria"] == "actividad" and prov and prov["rol"] != "operador_actividades":
            errores.append(f"{s['id']}: actividad de un proveedor que no es operador")
        if any(t["precio_centavos"] <= 0 for t in s["tarifas"]):
            errores.append(f"{s['id']}: tarifa no positiva")
    return errores


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--semilla", type=int, default=42)
    p.add_argument("--dias", type=int, default=120)
    p.add_argument("--desde", type=date.fromisoformat, default=date(2027, 1, 5))
    p.add_argument("--salida", type=Path, default=Path(__file__).resolve().parents[2] / "seed" / "cartagena")
    args = p.parse_args()

    datos = generar(args.semilla, args.desde, args.dias)
    errores = validar(datos)
    if errores:
        raise SystemExit("Datos inválidos:\n- " + "\n- ".join(errores))
    escribir(datos, args.salida)

    alo = sum(1 for s in datos["servicios"] if s["categoria"] == "alojamiento")
    act = len(datos["servicios"]) - alo
    print(f"Proveedores: {len(datos['proveedores'])} | Alojamientos: {alo} | Actividades: {act} | "
          f"Registros de disponibilidad: {len(datos['disponibilidad'])}")
    print(f"Escrito en: {args.salida}")


if __name__ == "__main__":
    main()
