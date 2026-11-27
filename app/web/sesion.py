"""Sesion del administrador del panel de estadisticas.

El usuario y la contrasena viven en variables de entorno (ADMIN_USUARIO y
ADMIN_CLAVE), nunca en el codigo. Si falta alguna, el panel queda cerrado.

Al entrar se entrega una cookie firmada con TOKEN_SECRET (HMAC-SHA256), con
vencimiento: nadie puede fabricarla sin el secreto ni alargarla. Es HttpOnly
(el JavaScript de la pagina no la lee) y SameSite=Lax.

Contra adivinar la contrasena: tras 5 intentos fallidos desde una misma
direccion en 15 minutos, esa direccion espera hasta que pasen.
"""

import hashlib
import hmac
import time
from collections import defaultdict, deque

from app.config import Settings

COOKIE = "bb_admin"
DURACION_SEGUNDOS = 8 * 60 * 60
MAX_INTENTOS = 5
VENTANA_SEGUNDOS = 15 * 60


def configurado(settings: Settings) -> bool:
    return bool(settings.admin_usuario and settings.admin_clave)


def credenciales_validas(usuario: str, clave: str, settings: Settings) -> bool:
    if not configurado(settings):
        return False
    # compare_digest tarda lo mismo acierte o no: no delata cuantas letras coinciden.
    usuario_ok = hmac.compare_digest(usuario.encode(), settings.admin_usuario.encode())
    clave_ok = hmac.compare_digest(clave.encode(), settings.admin_clave.encode())
    return usuario_ok and clave_ok


def _firma(contenido: str, secreto: str) -> str:
    return hmac.new(secreto.encode(), contenido.encode(), hashlib.sha256).hexdigest()


def crear(usuario: str, secreto: str, ahora: float | None = None) -> str:
    vence = int((ahora or time.time()) + DURACION_SEGUNDOS)
    contenido = f"{usuario}|{vence}"
    return f"{contenido}|{_firma(contenido, secreto)}"


def leer(valor: str | None, secreto: str, ahora: float | None = None) -> str | None:
    """El usuario de una cookie valida y vigente, o None."""
    if not valor or valor.count("|") != 2:
        return None
    usuario, vence, firma = valor.split("|")
    if not hmac.compare_digest(firma, _firma(f"{usuario}|{vence}", secreto)):
        return None
    try:
        if int(vence) < (ahora or time.time()):
            return None
    except ValueError:
        return None
    return usuario


class Limitador:
    """Cuenta intentos fallidos por direccion, en memoria."""

    def __init__(self, maximo: int = MAX_INTENTOS, ventana: float = VENTANA_SEGUNDOS) -> None:
        self._maximo = maximo
        self._ventana = ventana
        self._fallos: dict[str, deque[float]] = defaultdict(deque)

    def _limpiar(self, clave: str, ahora: float) -> deque[float]:
        fallos = self._fallos[clave]
        while fallos and fallos[0] <= ahora - self._ventana:
            fallos.popleft()
        return fallos

    def bloqueado(self, clave: str, ahora: float | None = None) -> bool:
        return len(self._limpiar(clave, ahora or time.time())) >= self._maximo

    def fallo(self, clave: str, ahora: float | None = None) -> None:
        momento = ahora or time.time()
        self._limpiar(clave, momento).append(momento)

    def exito(self, clave: str) -> None:
        self._fallos.pop(clave, None)
