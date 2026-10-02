"""Normalizacion de texto que comparten el onboarding y la deteccion de crisis.

La gente escribe "Sí", "si", "SI" y "¡sí!" para decir lo mismo. Antes de
comparar con cualquier lista de frases hay que dejar todo parejo. La enie se
respeta a proposito: "ano" y "año" no son la misma palabra.
"""

import re

_TILDES = str.maketrans(
    "áéíóúüàèìòùâêîôûÁÉÍÓÚÜÀÈÌÒÙÂÊÎÔÛ",
    "aeiouuaeiouaeiouAEIOUUAEIOUAEIOU",
)
_NO_PALABRA = re.compile(r"[^\w\s]", re.UNICODE)
_ESPACIOS = re.compile(r"\s+")


def normalizar(texto: str) -> str:
    """Minusculas, sin tildes, sin signos y con un solo espacio entre palabras."""
    sin_tildes = texto.translate(_TILDES).lower()
    sin_signos = _NO_PALABRA.sub(" ", sin_tildes)
    return _ESPACIOS.sub(" ", sin_signos).strip()
