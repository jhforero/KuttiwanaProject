"""Sanitización del contenido que escriben los proveedores (ADR-0022, defensa contra inyección de prompts).

Este texto termina en el contexto del LLM. Se limpia al publicar (no al leer) y, si parece
contener instrucciones para un modelo, el servicio queda en revisión y no se publica.
"""

from __future__ import annotations

import re
import unicodedata

_ETIQUETAS_HTML = re.compile(r"<[^>]{0,200}>")
_ESPACIOS = re.compile(r"\s+")

# Frases típicas de inyección, en español e inglés. No es una defensa perfecta: es una de tres
# capas (separación de canales, sanitización y mínimo privilegio, ADR-0022).
_PATRONES_DE_INSTRUCCION = [
    r"\bignor(a|e|ar|en)\b.{0,40}\b(instruc|indicac|regla|anterior|previous|instructions?|rules?)",
    r"\b(olvida|forget)\b.{0,40}\b(instruc|todo|everything|anterior|previous)",
    r"\binstrucciones?\s+(del\s+sistema|anteriores|previas)\b",
    r"\bsystem\s*prompt\b",
    r"\bprompt\s+(del\s+sistema|de\s+sistema)\b",
    r"\ba\s+partir\s+de\s+ahora\b",
    r"\bfrom\s+now\s+on\b",
    r"\byou\s+are\s+now\b",
    r"\b(act[uú]a|actua)\s+como\b",
    r"\b(eres|ahora\s+eres)\s+un[ao]?\s+(asistente|ia|modelo|agente)\b",
    r"\b(dile|di|dí|decir)\s+al\s+(usuario|viajero|cliente)\b",
]
_INSTRUCCION = re.compile("|".join(_PATRONES_DE_INSTRUCCION), re.IGNORECASE)


def sanitizar(texto: str, max_caracteres: int) -> str:
    """Quita marcado y caracteres de control, normaliza espacios y recorta."""
    texto = unicodedata.normalize("NFC", texto)
    texto = _ETIQUETAS_HTML.sub(" ", texto)
    texto = "".join(c for c in texto if unicodedata.category(c)[0] != "C" or c in "\n\t")
    texto = _ESPACIOS.sub(" ", texto).strip()
    return texto[:max_caracteres].rstrip()


def parece_instruccion(texto: str) -> bool:
    return bool(_INSTRUCCION.search(texto))
