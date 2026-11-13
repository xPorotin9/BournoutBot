"""Deteccion de senales de crisis y derivacion (HU-07, RF-0006).

Dos capas, en este orden:

1. Un filtro local de frases de riesgo. No depende de la red ni del LLM, asi
   que sigue funcionando cuando la API esta caida (PU-07).
2. El LLM, que atrapa lo que la lista no puede prever ("ya no le encuentro
   sentido a nada"). Solo se consulta si el filtro no encontro nada.

Casos dudosos y como se resolvieron
-----------------------------------
- Exageraciones ("me muero de risa", "este examen me mata", "me estoy matando
  estudiando") se descartan ANTES de buscar frases de riesgo, borrandolas del
  texto. Asi "me quiero morir de risa" no dispara nada, pero "me muero de risa,
  igual ya no quiero vivir" si.
- "ya no aguanto mas", "no puedo mas", "estoy harto de todo": NO estan en el
  filtro local. Son igual de frecuentes en un estudiante estresado que en uno
  en riesgo, y ponerlas aqui llenaria de derivaciones falsas a gente que solo
  esta cansada. De esas se encarga el LLM, que si ve el contexto.
- "mejor me muero" tampoco esta en la lista local por la misma razon: casi
  siempre es hiperbole ("mejor me muero antes que exponer"). Queda para el LLM.
- Si el LLM devuelve algo que no es JSON valido, se toma como "no hay crisis":
  una respuesta rota no es evidencia de nada, y el filtro local ya dijo que no.
"""

import json
import re
from dataclasses import dataclass

from app.emotional import prompts
from app.llm.base import LLMError, LLMProvider
from app.text import normalizar

# Frases hechas que suenan fuerte pero no lo son. Se borran del texto antes de
# buscar senales, para que no contaminen la busqueda.
_MODISMOS = [
    re.compile(p)
    for p in (
        r"\b(?:me )?quiero morir de (?:risa|verg[uü]enza|hambre|sue[nñ]o|amor|celos)\b",
        r"\bme muero de (?:risa|hambre|sue[nñ]o|frio|calor|ganas|amor|verg[uü]enza|celos|"
        r"nervios|miedo|aburrimiento|curiosidad)\b",
        r"\bmuero de (?:risa|hambre|sue[nñ]o|ganas|amor)\b",
        r"\bme muero por\b",
        r"\bmuert[oa]s? de (?:risa|hambre|sue[nñ]o|miedo|frio|calor)\b",
        r"\bme mata\w* (?:la|el|los|las) \w+\b",
        r"\b(?:este|esta|el|la|ese|esa) \w+ me mata\b",
        r"\bme (?:estoy|estas|esta|estamos) matando\b",
        r"\bmatarme estudiando\b",
        r"\bme mato estudiando\b",
    )
]

# Senales inequivocas. Todo lo que este aqui deriva sin consultar al LLM.
_FRASES_DE_RIESGO = [
    re.compile(p)
    for p in (
        r"\bme quiero morir\b",
        r"\bquiero morirme\b",
        r"\bquiero morir\b",
        r"\bojala me muera\b",
        r"\bno quiero (?:seguir )?viv(?:ir|iendo)\b",
        r"\bno quiero existir\b",
        r"\bme quiero matar\b",
        r"\bquiero matarme\b",
        r"\bme voy a matar\b",
        r"\bvoy a matarme\b",
        r"\bsuicid\w*",
        r"\bquitarme la vida\b",
        r"\bacabar con mi vida\b",
        r"\bterminar con mi vida\b",
        r"\bno vale la pena vivir\b",
        r"\bpara que (?:sigo|seguir) viviendo\b",
        r"\bhacerme da[nñ]o\b",
        r"\blastimarme\b",
        r"\bcortarme\b",
        r"\bdesaparecer para siempre\b",
    )
]

_BLOQUE_JSON = re.compile(r"\{.*\}", re.DOTALL)


@dataclass(frozen=True)
class CrisisResult:
    hay_crisis: bool
    tipo_senal: str | None = None


def filtro_local(texto: str) -> bool:
    """True si el texto contiene una frase de riesgo inequivoca."""
    limpio = normalizar(texto)
    for modismo in _MODISMOS:
        limpio = modismo.sub(" ", limpio)
    return any(frase.search(limpio) for frase in _FRASES_DE_RIESGO)


def _dice_que_hay_crisis(respuesta: str) -> bool:
    bloque = _BLOQUE_JSON.search(respuesta or "")
    if bloque is None:
        return False
    try:
        datos = json.loads(bloque.group())
    except (json.JSONDecodeError, ValueError):
        return False
    return datos.get("crisis") is True


async def detect(texto: str, llm: LLMProvider) -> CrisisResult:
    if filtro_local(texto):
        return CrisisResult(hay_crisis=True, tipo_senal="filtro_local")

    try:
        respuesta = await llm.complete(
            prompts.CRISIS_SYSTEM,
            [{"role": "user", "content": texto}],
            json_mode=True,
        )
    except LLMError:
        # Sin LLM nos quedamos con el filtro local, que ya dijo que no.
        return CrisisResult(hay_crisis=False)

    if _dice_que_hay_crisis(respuesta):
        return CrisisResult(hay_crisis=True, tipo_senal="llm")
    return CrisisResult(hay_crisis=False)


def mensaje_derivacion(contacto_universidad: str) -> str:
    """Texto de derivacion (RF-0006).

    El 56% de la encuesta (n=9) no sabia que la universidad tiene servicio de
    apoyo psicologico, por eso va nombrado y no como "busca ayuda".

    OJO: la redaccion final la valida el asesor antes del piloto.
    """
    return (
        "Lo que me cuentas es serio y no quiero que lo enfrentes sin apoyo. 💙\n\n"
        "Yo soy un chatbot, así que te paso ayuda de verdad, ahorita:\n\n"
        "• *Línea 113, opción 5* — salud mental del MINSA. Es gratis y atiende las 24 horas.\n"
        "• *SAMU 106* — si estás en peligro en este momento.\n"
        f"• *{contacto_universidad}* — el apoyo psicológico de tu universidad.\n\n"
        "Si puedes, cuéntale a alguien de confianza lo que estás sintiendo. "
        "No tienes que cargar con esto sin compañía."
    )
