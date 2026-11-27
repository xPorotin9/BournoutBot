"""Extraccion de tareas desde lenguaje natural (HU-08, RF-0007).

Dos pasos, igual que en la deteccion de crisis:

1. `podria_ser_tarea()`: filtro local y barato. Busca alguna pista de fecha,
   hora o un pedido de agendar. Sin pista no se consulta al LLM, asi un
   mensaje de desahogo no paga una llamada extra.
2. `extraer()`: el LLM arma titulo, fecha, hora, hora de fin y descripcion.

El modelo no sabe que dia es hoy, y "el viernes" no significa nada sin eso:
por eso la fecha actual viaja en el prompt.

Todo lo que el modelo devuelva mal formado termina en "no hay tarea" o en
"falta la fecha". Es preferible volver a preguntar que agendar algo inventado.
"""

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, time

from app.llm.base import LLMError, LLMProvider
from app.tasks import prompts
from app.text import normalizar

DIAS = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo")
_MESES = (
    "enero|febrero|marzo|abril|mayo|junio|julio|agosto|"
    "septiembre|setiembre|octubre|noviembre|diciembre"
)

_PISTAS = [
    re.compile(p)
    for p in (
        r"\b(?:hoy|ma[nñ]ana)\b",
        r"\b(?:" + "|".join(DIAS) + r")\b",
        r"\b\d{1,2} de (?:" + _MESES + r")\b",
        r"\b\d{1,2} \d{1,2}(?: \d{2,4})?\b",  # 20/11 ya normalizado a "20 11"
        r"\ba las? \d{1,2}\b",
        r"\b\d{1,2} ?(?:am|pm)\b",
        r"\b(?:proxima|otra|esta) semana\b",
        r"\b(?:agenda\w*|anota\w*|apunta\w*|recuerdame|registra\w*|programa\w*)\b",
    )
]

_BLOQUE_JSON = re.compile(r"\{.*\}", re.DOTALL)
_HORA = re.compile(r"^(\d{1,2}):(\d{2})$")


@dataclass(frozen=True)
class TareaExtraida:
    es_tarea: bool
    titulo: str = ""
    fecha: date | None = None
    hora: time | None = None
    hora_fin: time | None = None
    descripcion: str | None = None

    @property
    def falta_fecha(self) -> bool:
        return self.es_tarea and self.fecha is None


NO_ES_TAREA = TareaExtraida(es_tarea=False)


def podria_ser_tarea(texto: str) -> bool:
    limpio = normalizar(texto)
    return any(pista.search(limpio) for pista in _PISTAS)


def _leer_fecha(valor: object, hoy: date) -> date | None:
    if not isinstance(valor, str):
        return None
    try:
        fecha = date.fromisoformat(valor.strip())
    except ValueError:
        return None
    # Una fecha pasada casi siempre es el modelo equivocandose de semana.
    return fecha if fecha >= hoy else None


def _leer_hora(valor: object) -> time | None:
    if not isinstance(valor, str):
        return None
    m = _HORA.match(valor.strip())
    if m is None:
        return None
    horas, minutos = int(m.group(1)), int(m.group(2))
    if horas > 23 or minutos > 59:
        return None
    return time(horas, minutos)


def _leer_hora_fin(valor: object, hora: time | None) -> time | None:
    # Sin inicio no hay rango, y un fin que no va despues del inicio es un
    # error del modelo: en ambos casos el evento queda con la duracion normal.
    fin = _leer_hora(valor)
    if hora is None or fin is None or fin <= hora:
        return None
    return fin


def _interpretar(respuesta: str, hoy: date) -> TareaExtraida:
    bloque = _BLOQUE_JSON.search(respuesta or "")
    if bloque is None:
        return NO_ES_TAREA
    try:
        datos = json.loads(bloque.group())
    except (json.JSONDecodeError, ValueError):
        return NO_ES_TAREA
    if not isinstance(datos, dict) or datos.get("es_tarea") is not True:
        return NO_ES_TAREA

    titulo = datos.get("titulo")
    if not isinstance(titulo, str) or not titulo.strip():
        return NO_ES_TAREA

    descripcion = datos.get("descripcion")
    if not isinstance(descripcion, str) or not descripcion.strip():
        descripcion = None

    hora = _leer_hora(datos.get("hora"))
    return TareaExtraida(
        es_tarea=True,
        titulo=titulo.strip()[:120],
        fecha=_leer_fecha(datos.get("fecha"), hoy),
        hora=hora,
        hora_fin=_leer_hora_fin(datos.get("hora_fin"), hora),
        descripcion=descripcion.strip()[:500] if descripcion else None,
    )


def _system(ahora: datetime, anterior: TareaExtraida | None) -> str:
    system = prompts.EXTRACTOR_SYSTEM.format(
        dia_semana=DIAS[ahora.weekday()],
        hoy=ahora.date().isoformat(),
        hora=ahora.strftime("%H:%M"),
    )
    if anterior is not None:
        system += prompts.CORRECCION.format(
            titulo=anterior.titulo,
            fecha=anterior.fecha.isoformat() if anterior.fecha else "sin fecha",
            hora=anterior.hora.strftime("%H:%M") if anterior.hora else "sin hora",
            hora_fin=(
                f"hasta las {anterior.hora_fin:%H:%M}" if anterior.hora_fin else "sin hora de fin"
            ),
        )
    return system


async def extraer(
    texto: str,
    llm: LLMProvider,
    ahora: datetime,
    *,
    anterior: TareaExtraida | None = None,
) -> TareaExtraida:
    """`ahora` es la hora local del estudiante (Lima), no UTC."""
    try:
        respuesta = await llm.complete(
            _system(ahora, anterior),
            [{"role": "user", "content": texto}],
            json_mode=True,
        )
    except LLMError:
        return NO_ES_TAREA
    return _interpretar(respuesta, ahora.date())
