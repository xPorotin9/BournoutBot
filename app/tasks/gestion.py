"""Entender un pedido de modificar o cancelar algo ya agendado (HU-11, HU-12).

Igual que el extractor, en dos pasos:

1. `podria_ser_gestion()`: filtro local por verbos de cambio ("cambia",
   "mueve", "cancela", "ya no tengo"...). Sin esa pista no se consulta al LLM.
2. `interpretar()`: el LLM recibe la agenda de la persona con un id por
   compromiso y responde cual quiere tocar y que cambia.

El modelo elige de una lista cerrada: si devuelve un id que no esta en la
agenda, se toma como "no encontre ese compromiso" y nunca se toca otra cosa.
"""

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, time

from app.llm.base import LLMError, LLMProvider
from app.tasks import prompts
from app.tasks.extractor import DIAS
from app.text import normalizar

_PISTAS = re.compile(
    r"\b(?:cambia\w*|mueve\w*|mover|movelo|pasa(?:lo|la|r)|pasalo\w*|pasala\w*"
    r"|pasa (?:el|la|los|las|mi|mis)"
    r"|reprograma\w*|posterga\w*|adelanta\w*|atrasa\w*|modifica\w*"
    r"|cancela\w*|borra\w*|elimina\w*|quita\w*|anula\w*"
    r"|ya no (?:tengo|hay|va|voy))\b"
)
_BLOQUE_JSON = re.compile(r"\{.*\}", re.DOTALL)
_HORA = re.compile(r"^(\d{1,2}):(\d{2})$")
_ACCIONES = {"modificar", "cancelar"}


@dataclass(frozen=True)
class ItemAgenda:
    id: int
    titulo: str
    fecha: date
    hora: time | None = None
    hora_fin: time | None = None


@dataclass(frozen=True)
class Gestion:
    """accion: modificar | cancelar | no_encontrada | falta_cambio | ninguna"""

    accion: str
    tarea_id: int | None = None
    titulo: str | None = None
    fecha: date | None = None
    hora: time | None = None
    hora_fin: time | None = None


NINGUNA = Gestion(accion="ninguna")


def podria_ser_gestion(texto: str) -> bool:
    return bool(_PISTAS.search(normalizar(texto)))


def _leer_hora(valor: object) -> time | None:
    if not isinstance(valor, str):
        return None
    m = _HORA.match(valor.strip())
    if m is None or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        return None
    return time(int(m.group(1)), int(m.group(2)))


def _leer_fecha(valor: object, hoy: date) -> date | None:
    if not isinstance(valor, str):
        return None
    try:
        fecha = date.fromisoformat(valor.strip())
    except ValueError:
        return None
    return fecha if fecha >= hoy else None


def _interpretar(respuesta: str, hoy: date, ids: set[int]) -> Gestion:
    bloque = _BLOQUE_JSON.search(respuesta or "")
    if bloque is None:
        return NINGUNA
    try:
        datos = json.loads(bloque.group())
    except (json.JSONDecodeError, ValueError):
        return NINGUNA
    if not isinstance(datos, dict) or datos.get("accion") not in _ACCIONES:
        return NINGUNA

    tarea_id = datos.get("id")
    if not isinstance(tarea_id, int) or tarea_id not in ids:
        return Gestion(accion="no_encontrada")

    if datos["accion"] == "cancelar":
        return Gestion(accion="cancelar", tarea_id=tarea_id)

    titulo = datos.get("titulo")
    titulo = titulo.strip()[:120] if isinstance(titulo, str) and titulo.strip() else None
    cambio = Gestion(
        accion="modificar",
        tarea_id=tarea_id,
        titulo=titulo,
        fecha=_leer_fecha(datos.get("fecha"), hoy),
        hora=_leer_hora(datos.get("hora")),
        hora_fin=_leer_hora(datos.get("hora_fin")),
    )
    if not any((cambio.titulo, cambio.fecha, cambio.hora, cambio.hora_fin)):
        return Gestion(accion="falta_cambio", tarea_id=tarea_id)
    return cambio


def _linea(item: ItemAgenda) -> str:
    if item.hora is None:
        cuando = "todo el dia"
    elif item.hora_fin is None:
        cuando = item.hora.strftime("%H:%M")
    else:
        cuando = f"{item.hora:%H:%M}-{item.hora_fin:%H:%M}"
    return f"id={item.id} | {item.titulo} | {item.fecha.isoformat()} | {cuando}"


async def interpretar(
    texto: str, llm: LLMProvider, ahora: datetime, agenda: list[ItemAgenda]
) -> Gestion:
    """`ahora` es la hora local del estudiante (Lima), no UTC."""
    system = prompts.GESTION_SYSTEM.format(
        dia_semana=DIAS[ahora.weekday()],
        hoy=ahora.date().isoformat(),
        hora=ahora.strftime("%H:%M"),
        agenda="\n".join(_linea(item) for item in agenda),
    )
    try:
        respuesta = await llm.complete(system, [{"role": "user", "content": texto}], json_mode=True)
    except LLMError:
        return NINGUNA
    return _interpretar(respuesta, ahora.date(), {item.id for item in agenda})
