"""Fotos reales de Cartagena y alrededores para el catálogo ficticio.

Los negocios son inventados, pero las fotos son reales: lugares, barrios y paisajes de la zona,
tomadas de Unsplash y libres de uso bajo la Licencia Unsplash (https://unsplash.com/license).
Cada servicio guarda solo la DIRECCIÓN de la foto y el crédito del autor (ADR-0017).

La foto ilustra la zona o el tipo de experiencia; no es la casa ni la lancha real del anunciante.
"""

from __future__ import annotations


def _u(foto: str) -> str:
    return f"https://images.unsplash.com/{foto}?w=1080&q=70&auto=format&fit=crop"


# Banco de fotos: clave → (dirección, crédito)
BANCO = {
    "murallas": (_u("photo-1584115937617-2606161f3411"), "Marco Almanza / Unsplash"),
    "torre_reloj": (_u("photo-1714739868340-c3bb4ed0a583"), "Laura Angulo / Unsplash"),
    "calle_santo_domingo": (_u("photo-1454873447885-cf1b26ac02e7"), "Maarten van den Heuvel / Unsplash"),
    "calle_colonial": (_u("photo-1534035265253-afe22046ba98"), "Ricardo Gomez Angel / Unsplash"),
    "vista_muralla": (_u("photo-1633394027858-fff49145f120"), "felipe prieto / Unsplash"),
    "castillo": (_u("photo-1672984181706-68495d988419"), "Alan de la Cruz / Unsplash"),
    "isla": (_u("photo-1576475510454-b0af18970e6d"), "Darren Lawrence / Unsplash"),
    "lancha": (_u("photo-1723502436200-6aaaa56cc1d5"), "Diego Céspedes Cabrera / Unsplash"),
    "bahia": (_u("photo-1708716175154-32344ec0868a"), "Chema Photo / Unsplash"),
    "atardecer": (_u("photo-1444546099647-e96ebaff3019"), "Armando Castillejos / Unsplash"),
    "verde": (_u("photo-1672851612881-775cfd248971"), "David Restrepo / Unsplash"),
}

# Servicio → fotos (la primera es la portada)
POR_SERVICIO = {
    "srv-alo-01": ["calle_santo_domingo", "calle_colonial", "torre_reloj"],
    "srv-alo-02": ["bahia", "vista_muralla", "atardecer"],
    "srv-alo-03": ["vista_muralla", "bahia"],
    "srv-alo-04": ["calle_colonial", "calle_santo_domingo"],
    "srv-alo-05": ["calle_colonial", "torre_reloj", "calle_santo_domingo"],
    "srv-alo-06": ["murallas", "calle_colonial", "atardecer"],
    "srv-alo-07": ["bahia", "isla"],
    "srv-alo-08": ["isla", "lancha", "atardecer"],
    "srv-alo-09": ["lancha", "isla"],
    "srv-alo-10": ["vista_muralla", "atardecer"],
    "srv-alo-11": ["isla", "lancha", "atardecer"],
    "srv-alo-12": ["vista_muralla", "bahia"],
    "srv-alo-13": ["isla", "atardecer"],
    "srv-alo-14": ["calle_santo_domingo", "torre_reloj", "murallas"],
    "srv-alo-15": ["verde", "calle_colonial"],
    "srv-act-01": ["lancha", "isla"],
    "srv-act-02": ["isla", "lancha"],
    "srv-act-03": ["isla", "lancha"],
    "srv-act-04": ["lancha", "isla"],
    "srv-act-05": ["murallas", "torre_reloj", "calle_santo_domingo"],
    "srv-act-06": ["castillo", "vista_muralla"],
    "srv-act-07": ["calle_colonial", "calle_santo_domingo"],
    "srv-act-08": ["calle_santo_domingo", "calle_colonial"],
    "srv-act-09": ["atardecer", "vista_muralla"],
    "srv-act-10": ["bahia", "isla"],
    "srv-act-11": ["torre_reloj", "calle_colonial"],
    "srv-act-12": ["bahia", "verde"],
    "srv-act-13": ["atardecer", "lancha"],
    "srv-act-14": ["calle_colonial", "calle_santo_domingo"],
    "srv-act-15": ["atardecer", "bahia"],
}


def fotos_de(servicio_id: str) -> list[dict[str, str]]:
    return [{"url": BANCO[k][0], "credito": BANCO[k][1]} for k in POR_SERVICIO.get(servicio_id, [])]
