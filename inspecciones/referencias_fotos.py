"""Énfasis de referencias en el texto, sin modificar el contenido guardado."""
import re
from xml.sax.saxutils import escape

_NUMERO = r"(?:(?:n(?:[úu]m(?:ero)?|ro)?\.?[^\S\r\n]*[º°oª]?\.?|#)[^\S\r\n]*)?\d+[a-z]?(?!\w)"
_FOTO = r"(?:fotos?|fotograf[ií]as?)"
_REFERENCIA = re.compile(
    rf"\b(?:(?:ver|v[eé]ase|v[eé]anse|revisar|consultar)[^\S\r\n]+(?:las?[^\S\r\n]+)?)?"
    rf"{_FOTO}(?:[^\S\r\n]*:)?[^\S\r\n]*{_NUMERO}"
    rf"(?:[^\S\r\n]*(?:[,;/–—-]|\b(?:y|e|a|al|hasta)\b)[^\S\r\n]*(?:{_FOTO}[^\S\r\n]+)?{_NUMERO})*",
    re.IGNORECASE,
)


def fragmentos(texto):
    inicio = 0
    for match in _REFERENCIA.finditer(texto):
        if inicio < match.start():
            yield texto[inicio:match.start()], False
        yield match.group(), True
        inicio = match.end()
    if inicio < len(texto):
        yield texto[inicio:], False


def pdf(texto):
    return "".join(f"<b>{escape(s)}</b>" if negrita else escape(s)
                   for s, negrita in fragmentos(texto))
