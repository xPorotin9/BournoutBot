"""Respuesta empatica con seguimiento contextual (HU-05, HU-06).

El mensaje del usuario ya viene guardado por el router antes de llegar aqui,
asi que el historial que se lee incluye el turno actual como ultimo elemento.
De ese modo el LLM recibe la conversacion tal cual, sin que haya que anexar el
mensaje por separado ni arriesgarse a mandarlo dos veces.

El limite de palabras esta puesto dos veces a proposito: se le pide al modelo
en el prompt, y ademas se recorta al recibir la respuesta. Lo primero es lo que
da respuestas naturales; lo segundo es lo que garantiza que nunca llegue un
ladrillo de texto al celular de alguien que la esta pasando mal.
"""

from sqlalchemy.orm import Session

from app.emotional import prompts
from app.llm.base import LLMError, LLMProvider, Message
from app.storage import repo

MAX_PALABRAS = 80

_FINALES_DE_FRASE = (".", "?", "!", "…")


def _recortar(texto: str, maximo: int = MAX_PALABRAS) -> str:
    """Deja la respuesta en un tamano leible en WhatsApp, sin cortar a medias."""
    palabras = texto.split()
    if len(palabras) <= maximo:
        return texto.strip()

    recorte = " ".join(palabras[:maximo])
    corte = max(recorte.rfind(final) for final in _FINALES_DE_FRASE)
    if corte != -1:
        return recorte[: corte + 1].strip()
    return recorte.strip() + "…"


def _a_mensajes_api(historial: list) -> list[Message]:
    return [
        {"role": "assistant" if m.rol == "assistant" else "user", "content": m.texto}
        for m in historial
    ]


async def responder(
    session: Session,
    user_id: int,
    emocion: str,
    llm: LLMProvider,
    history_turns: int,
) -> str:
    """Genera la respuesta, la guarda en el historial y la devuelve."""
    historial = repo.get_recent_history(session, user_id, history_turns)

    try:
        cruda = await llm.complete(prompts.respuesta_system(emocion), _a_mensajes_api(historial))
    except LLMError:
        cruda = prompts.RESPUESTA_DE_RESPALDO

    texto = _recortar(cruda) or prompts.RESPUESTA_DE_RESPALDO
    repo.save_message(session, user_id, "assistant", texto)
    return texto
