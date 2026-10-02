"""Orquestador: decide que modulo atiende cada mensaje.

    mensaje
      |- onboarding           consentimiento antes que nada (HU-17/16/03)
      |- crisis               SIEMPRE antes del resto (HU-07)
      |- fuera de alcance     repliegue provisional (HU-14, definitivo en Sprint 4)
      |- clasificador         estado emocional (HU-04)
      |- responder            respuesta empatica con historial (HU-05, HU-06)

Dos decisiones de privacidad que conviene tener a la vista:

1. Mientras el usuario no haya dado su consentimiento no se guarda nada suyo,
   ni sus mensajes ni las respuestas del bot. Pedir permiso y archivar al mismo
   tiempo vaciaria de sentido el permiso.
2. Cuando se detecta una crisis se registra el episodio (usuario, fecha, tipo
   de senal) pero NO se guarda el mensaje. El compromiso del RNF-0003 dice que
   del episodio no se conserva el texto, y guardarlo en la tabla de mensajes
   seria conservarlo igual, solo que en otro lugar.
"""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.config import Settings
from app.emotional import crisis
from app.emotional.classifier import clasificar
from app.emotional.responder import responder
from app.fallback import FUERA_DE_ALCANCE, SIN_TEXTO, parece_fuera_de_alcance
from app.llm.base import LLMProvider
from app.onboarding import flow
from app.storage import repo


@dataclass(frozen=True)
class RespuestaChat:
    """Lo que hay que responder, mas lo que hizo falta para decidirlo.

    Los campos extra no se muestran al usuario: los usa el simulador de consola
    para depurar y, mas adelante, el registro anonimizado de uso (RF-0015).
    """

    texto: str
    emocion: str | None = None
    hubo_crisis: bool = False
    fuera_de_alcance: bool = False
    onboarding: bool = False


async def procesar_mensaje(
    session: Session,
    wa_hash: str,
    texto: str,
    llm: LLMProvider,
    settings: Settings,
) -> RespuestaChat:
    user = repo.get_or_create_user(session, wa_hash)

    paso = flow.procesar(session, user, texto)
    if not paso.continuar:
        return RespuestaChat(texto=paso.reply or SIN_TEXTO, onboarding=True)

    if not texto.strip():
        return RespuestaChat(texto=SIN_TEXTO)

    senal = await crisis.detect(texto, llm)
    if senal.hay_crisis:
        repo.save_crisis_event(session, user.id, tipo_senal=senal.tipo_senal or "desconocido")
        return RespuestaChat(
            texto=crisis.mensaje_derivacion(settings.contacto_psicologia_univ),
            hubo_crisis=True,
        )

    if parece_fuera_de_alcance(texto):
        return RespuestaChat(texto=FUERA_DE_ALCANCE, fuera_de_alcance=True)

    clasificacion = await clasificar(texto, llm)
    repo.save_message(session, user.id, "user", texto, emocion=clasificacion.emocion)

    respuesta = await responder(
        session,
        user.id,
        clasificacion.emocion,
        llm,
        history_turns=settings.history_turns,
    )
    return RespuestaChat(texto=respuesta, emocion=clasificacion.emocion)
