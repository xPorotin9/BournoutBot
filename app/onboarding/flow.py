"""Maquina de estados del onboarding (HU-17 -> HU-16 -> HU-03).

    NUEVO -> PRESENTADO -> PRIVACIDAD_MOSTRADA -> ACEPTADO
                                               -> RECHAZADO

Mientras el usuario no este en ACEPTADO, ningun mensaje llega al modulo
emocional (PU-05). Quien rechazo puede volver a aceptar despues: negarse una
vez no deberia dejarlo fuera para siempre.
"""

import re
from dataclasses import dataclass
from typing import Literal

from sqlalchemy.orm import Session

from app.onboarding import messages
from app.storage import repo
from app.storage.models import EstadoOnboarding, User
from app.text import normalizar

Interpretacion = Literal["acepta", "rechaza", "ambiguo"]

ACEPTACIONES = {
    "acepto",
    "si",
    "si acepto",
    "ya acepto",
    "ok",
    "oka",
    "okay",
    "de acuerdo",
    "estoy de acuerdo",
    "dale",
    "ya",
    "claro",
    "esta bien",
    "confirmo",
    "sip",
    "yes",
}

RECHAZOS = {
    "no",
    "no acepto",
    "no gracias",
    "no quiero",
    "no estoy de acuerdo",
    "prefiero no",
    "rechazo",
    "nel",
    "paso",
    "cancelar",
}

# "no acepto nada de esto", "no, no acepto": la negacion manda sobre el verbo.
_NEGACION_ANTES_DE_ACEPTAR = re.compile(r"\bno\b.{0,20}\bacepto\b")
_ACEPTA = re.compile(r"\bacepto\b")


@dataclass(frozen=True)
class OnboardingResult:
    """Que responder y si el mensaje debe seguir al resto del chatbot."""

    reply: str | None
    continuar: bool


def interpretar_respuesta(texto: str) -> Interpretacion:
    """Decide si el usuario acepto, rechazo, o no se entiende.

    Ante la duda devuelve "ambiguo" y el flujo vuelve a preguntar: dar por
    aceptado un consentimiento que no fue claro seria lo peor que podria pasar.
    """
    t = normalizar(texto)
    if t in RECHAZOS:
        return "rechaza"
    if t in ACEPTACIONES:
        return "acepta"
    if _NEGACION_ANTES_DE_ACEPTAR.search(t):
        return "rechaza"
    if _ACEPTA.search(t):
        return "acepta"
    return "ambiguo"


def procesar(session: Session, user: User, texto: str) -> OnboardingResult:
    estado = user.estado_onboarding

    if estado is EstadoOnboarding.ACEPTADO:
        return OnboardingResult(reply=None, continuar=True)

    if estado is EstadoOnboarding.NUEVO:
        repo.set_estado_onboarding(session, user.id, EstadoOnboarding.PRESENTADO)
        return OnboardingResult(reply=messages.PRESENTACION, continuar=False)

    if estado is EstadoOnboarding.PRESENTADO:
        repo.set_estado_onboarding(session, user.id, EstadoOnboarding.PRIVACIDAD_MOSTRADA)
        return OnboardingResult(reply=messages.PRIVACIDAD, continuar=False)

    respuesta = interpretar_respuesta(texto)

    if estado is EstadoOnboarding.PRIVACIDAD_MOSTRADA:
        if respuesta == "acepta":
            repo.registrar_consentimiento(session, user.id)
            return OnboardingResult(reply=messages.BIENVENIDA, continuar=False)
        if respuesta == "rechaza":
            repo.set_estado_onboarding(session, user.id, EstadoOnboarding.RECHAZADO)
            return OnboardingResult(reply=messages.DESPEDIDA, continuar=False)
        return OnboardingResult(reply=messages.PEDIR_CONFIRMACION, continuar=False)

    # EstadoOnboarding.RECHAZADO
    if respuesta == "acepta":
        repo.registrar_consentimiento(session, user.id)
        return OnboardingResult(reply=messages.BIENVENIDA, continuar=False)
    return OnboardingResult(reply=messages.BLOQUEADO, continuar=False)
