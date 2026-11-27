"""Flujo de una tarea: extraer, confirmar y registrar (HU-08, HU-09, HU-10).

    mensaje con pista de fecha
        -> extractor (LLM)
        -> propuesta guardada + "¿Lo agendo asi?"
    "si"  -> evento en Google Calendar
    "no"  -> se descarta
    otra cosa -> se intenta leer como correccion de la propuesta

Nada llega al calendario sin un "si" explicito. Y si la persona todavia no
vinculo su Google, la propuesta igual se guarda: recibe el enlace y, al
volver, su "si" registra lo que estaba esperando.

`atender()` devuelve None cuando el mensaje no era para este modulo; el router
entonces sigue con el modulo emocional.
"""

import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.calendar import seguridad
from app.calendar.base import CalendarAuthError, CalendarError, CalendarProvider, EventoCalendario
from app.config import Settings
from app.llm.base import LLMProvider
from app.onboarding.flow import ACEPTACIONES, RECHAZOS
from app.storage import repo
from app.storage.models import Task, User
from app.tasks import extractor, mensajes
from app.tasks.extractor import TareaExtraida
from app.text import normalizar

logger = logging.getLogger(__name__)


def _url_de_vinculacion(user: User, settings: Settings) -> str:
    state = seguridad.firmar_state(user.id, settings.token_secret)
    return f"{settings.url_publica}/oauth/google/start?state={state}"


def _pedir_vinculacion(
    user: User, tarea: Task, settings: Settings, *, perdido: bool = False
) -> str:
    return mensajes.enlace(
        _url_de_vinculacion(user, settings),
        tarea.titulo,
        tarea.fecha,
        tarea.hora,
        tarea.hora_fin,
        perdido=perdido,
    )


def _refresh_token(session: Session, user: User, settings: Settings) -> str | None:
    cifrado = repo.get_google_token(session, user.id)
    if cifrado is None:
        return None
    try:
        return seguridad.descifrar(cifrado, settings.token_secret)
    except seguridad.TokenIlegible:
        # Cambio TOKEN_SECRET o el dato se daño: ese permiso ya no sirve.
        logger.warning("token de Google ilegible para el usuario %s", user.wa_hash[:8])
        repo.delete_google_token(session, user.id)
        return None


async def _registrar(
    session: Session, user: User, tarea: Task, calendar: CalendarProvider, settings: Settings
) -> str:
    refresh = _refresh_token(session, user, settings)
    if refresh is None:
        return _pedir_vinculacion(user, tarea, settings)

    evento = EventoCalendario(
        titulo=tarea.titulo,
        fecha=tarea.fecha,
        hora=tarea.hora,
        hora_fin=tarea.hora_fin,
        descripcion=tarea.descripcion,
    )
    try:
        evento_id = await calendar.crear_evento(refresh, evento, zona_horaria=settings.zona_horaria)
    except CalendarAuthError:
        # CU-09 FA-01: la persona quito el permiso desde su cuenta de Google.
        repo.delete_google_token(session, user.id)
        return _pedir_vinculacion(user, tarea, settings, perdido=True)
    except CalendarError:
        # CU-09 FA-02: la propuesta se queda como esta para poder reintentar.
        logger.warning("fallo Google Calendar para el usuario %s", user.wa_hash[:8])
        return mensajes.ERROR_CALENDARIO

    repo.confirmar_tarea(session, tarea.id, google_event_id=evento_id)
    return mensajes.REGISTRADA


def _proponer(session: Session, user: User, extraida: TareaExtraida, settings: Settings) -> str:
    if extraida.fecha is None:
        return mensajes.FALTA_FECHA

    tarea = repo.save_propuesta(
        session,
        user.id,
        titulo=extraida.titulo,
        fecha=extraida.fecha,
        hora=extraida.hora,
        hora_fin=extraida.hora_fin,
        descripcion=extraida.descripcion,
    )
    if repo.get_google_token(session, user.id) is None:
        return _pedir_vinculacion(user, tarea, settings)
    return mensajes.propuesta(tarea.titulo, tarea.fecha, tarea.hora, tarea.hora_fin)


async def atender(
    session: Session,
    user: User,
    texto: str,
    llm: LLMProvider,
    calendar: CalendarProvider,
    settings: Settings,
    ahora: datetime,
) -> str | None:
    pendiente = repo.get_propuesta_vigente(session, user.id, settings.minutos_para_confirmar)

    if pendiente is not None:
        limpio = normalizar(texto)
        if limpio in ACEPTACIONES:
            return await _registrar(session, user, pendiente, calendar, settings)
        if limpio in RECHAZOS:
            repo.descartar_tarea(session, pendiente.id)
            return mensajes.DESCARTADA

        anterior = TareaExtraida(
            es_tarea=True,
            titulo=pendiente.titulo,
            fecha=pendiente.fecha,
            hora=pendiente.hora,
            hora_fin=pendiente.hora_fin,
        )
        extraida = await extractor.extraer(texto, llm, ahora, anterior=anterior)
    elif extractor.podria_ser_tarea(texto):
        extraida = await extractor.extraer(texto, llm, ahora)
    else:
        return None

    if not extraida.es_tarea:
        return None
    return _proponer(session, user, extraida, settings)
