"""Utilidades de privacidad (RNF-0003, Ley N.o 29733).

El numero de WhatsApp nunca se guarda en claro ni aparece en los logs: se
guarda su hash. El salt evita que alguien con la base de datos pueda probar
numeros peruanos uno por uno hasta encontrar coincidencias.
"""

import hashlib

from app.config import get_settings


def hash_wa_number(numero: str, salt: str | None = None) -> str:
    """Devuelve el identificador anonimo y estable de un numero de WhatsApp."""
    if salt is None:
        salt = get_settings().privacy_salt
    solo_digitos = "".join(c for c in numero if c.isdigit())
    return hashlib.sha256(f"{salt}:{solo_digitos}".encode()).hexdigest()
