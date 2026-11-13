"""Cifrado del token de Google y firma del enlace de vinculacion.

El refresh token es la llave del calendario de una persona. Se guarda cifrado
para que una copia de la base de datos, por si sola, no alcance para usarlo
(RNF-0003). La clave sale de `TOKEN_SECRET`, que vive solo en el .env.

El `state` viaja en el enlace que el bot manda por WhatsApp y vuelve en el
callback de Google. Va firmado: sin la firma, cualquiera podria armar un enlace
con el id de otro usuario y vincularle su propio calendario.
"""

import base64
import hashlib
import hmac

from cryptography.fernet import Fernet, InvalidToken


class TokenIlegible(Exception):
    """El token guardado no se pudo descifrar con el secreto actual."""


def _fernet(secreto: str) -> Fernet:
    clave = base64.urlsafe_b64encode(hashlib.sha256(secreto.encode()).digest())
    return Fernet(clave)


def cifrar(texto: str, secreto: str) -> str:
    return _fernet(secreto).encrypt(texto.encode()).decode()


def descifrar(cifrado: str, secreto: str) -> str:
    try:
        return _fernet(secreto).decrypt(cifrado.encode()).decode()
    except (InvalidToken, ValueError) as exc:
        raise TokenIlegible("no se pudo descifrar el token") from exc


def _firma(user_id: int, secreto: str) -> str:
    return hmac.new(secreto.encode(), f"state:{user_id}".encode(), hashlib.sha256).hexdigest()


def firmar_state(user_id: int, secreto: str) -> str:
    return f"{user_id}.{_firma(user_id, secreto)}"


def leer_state(state: str, secreto: str) -> int | None:
    """Devuelve el id del usuario, o None si el state fue alterado."""
    partes = (state or "").split(".")
    if len(partes) != 2 or not partes[0].isdigit():
        return None
    user_id = int(partes[0])
    if not hmac.compare_digest(partes[1], _firma(user_id, secreto)):
        return None
    return user_id
