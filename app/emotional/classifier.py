"""Clasificador del estado emocional (HU-04, RF-0003).

Le pide al LLM un JSON con la emocion y que tan seguro esta. Todo lo que no
sea una de las siete emociones del proyecto se convierte en `neutro`: es
preferible responder de forma neutra que responder como si la persona
estuviera triste cuando en realidad no lo dijo.

El reintento existe porque un timeout suelto es comun en redes moviles y no
significa que el modelo no pueda clasificar. Se reintenta una sola vez: mas
que eso haria esperar demasiado a alguien que esta escribiendo por WhatsApp.
"""

import json
import re
from dataclasses import dataclass

from app.emotional import prompts
from app.llm.base import LLMError, LLMProvider
from app.text import normalizar

NEUTRO = "neutro"

EMOCIONES = frozenset(
    {
        "estres",
        "tristeza",
        "ansiedad",
        "frustracion",
        "cansancio",
        "positivo",
        NEUTRO,
    }
)

_BLOQUE_JSON = re.compile(r"\{.*\}", re.DOTALL)
_INTENTOS = 2


@dataclass(frozen=True)
class Clasificacion:
    emocion: str
    confianza: float = 0.0
    hubo_reintento: bool = False


def _leer_confianza(valor: object) -> float:
    try:
        numero = float(valor)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0
    return min(1.0, max(0.0, numero))


def _interpretar(respuesta: str) -> tuple[str, float]:
    """Saca emocion y confianza de la respuesta cruda del modelo.

    Cualquier cosa rara -JSON invalido, emocion inventada, campo faltante-
    termina en neutro. Eso es el caso PU-10.
    """
    bloque = _BLOQUE_JSON.search(respuesta or "")
    if bloque is None:
        return NEUTRO, 0.0

    try:
        datos = json.loads(bloque.group())
    except (json.JSONDecodeError, ValueError):
        return NEUTRO, 0.0
    if not isinstance(datos, dict):
        return NEUTRO, 0.0

    cruda = datos.get("emocion")
    if not isinstance(cruda, str):
        return NEUTRO, 0.0

    emocion = normalizar(cruda)
    if emocion not in EMOCIONES:
        return NEUTRO, 0.0

    return emocion, _leer_confianza(datos.get("confianza"))


async def clasificar(texto: str, llm: LLMProvider) -> Clasificacion:
    hubo_reintento = False

    for intento in range(_INTENTOS):
        try:
            respuesta = await llm.complete(
                prompts.CLASIFICADOR_SYSTEM,
                [{"role": "user", "content": texto}],
                json_mode=True,
            )
        except LLMError:
            if intento + 1 < _INTENTOS:
                hubo_reintento = True
                continue
            return Clasificacion(emocion=NEUTRO, hubo_reintento=hubo_reintento)

        emocion, confianza = _interpretar(respuesta)
        return Clasificacion(emocion=emocion, confianza=confianza, hubo_reintento=hubo_reintento)

    return Clasificacion(emocion=NEUTRO, hubo_reintento=hubo_reintento)
