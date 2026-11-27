"""Flujo de una tarea: extraer, confirmar y registrar (HU-08, HU-09, HU-10),
y modificar o cancelar lo ya agendado (HU-11, HU-12).

    mensaje con pista de fecha
        -> extractor (LLM)
        -> propuesta guardada + "¿Lo agendo asi?"
    "si"  -> evento en Google Calendar ("si, asi esta bien", "guardalo", ...)
    "no"  -> se descarta ("no, mejor no", "no lo guardes", ...)
    otra cosa -> se intenta leer como correccion de la propuesta

Para lo ya agendado es igual: "pasalo a las 5" o "cancela la reunion" muestran
el cambio y esperan el "si" antes de tocar Google Calendar.

Nada llega al calendario sin un "si" explicito. Y si la persona todavia no
vinculo su Google, la propuesta igual se guarda: recibe el enlace y, al
volver, su "si" registra lo que estaba esperando.

`atender()` devuelve None cuando el mensaje no era para este modulo; el router
entonces sigue con el modulo emocional.
"""

import logging
import re
from datetime import date, datetime, time

from sqlalchemy.orm import Session

from app.calendar import seguridad
from app.calendar.base import CalendarAuthError, CalendarError, CalendarProvider, EventoCalendario
from app.config import Settings
from app.llm.base import LLMProvider
from app.onboarding.flow import ACEPTACIONES, RECHAZOS
from app.storage import repo
from app.storage.models import EstadoTarea, Task, TaskChange, User
from app.tasks import extractor, gestion, mensajes
from app.tasks.extractor import TareaExtraida
from app.text import normalizar

logger = logging.getLogger(__name__)

# Respuestas a "¿Lo agendo asi?" que no estan en las listas del onboarding.
# Solo cuentan si el resto del mensaje no trae una fecha u hora nueva: "si,
# pero a las 5" es una correccion, no una confirmacion.
_ORDEN_DE_GUARDAR = re.compile(
    r"^(?:(?:si|ok|dale|ya) )?(?:guarda|agenda|anota|apunta|registra|graba)\w*\b"
)
_AFIRMACION = re.compile(
    r"^(?:si|sip|ok|okay|oka|dale|ya|claro|listo|perfecto|correcto|exacto|confirmo"
    r"|de acuerdo|esta bien|asi esta bien|me parece bien)\b"
)
_NEGACION = re.compile(r"^no\b")


def _respuesta_a_propuesta(texto: str) -> str | None:
    """ "confirma", "rechaza" o None si el mensaje no responde a la propuesta."""
    limpio = normalizar(texto)
    if limpio in ACEPTACIONES:
        return "confirma"
    if limpio in RECHAZOS:
        return "rechaza"
    if " pero " in f" {limpio} ":
        return None
    if _ORDEN_DE_GUARDAR.match(limpio):
        resto = _ORDEN_DE_GUARDAR.sub("", limpio)
        return None if extractor.podria_ser_tarea(resto) else "confirma"
    if extractor.podria_ser_tarea(limpio):
        return None
    if _NEGACION.match(limpio):
        return "rechaza"
    if _AFIRMACION.match(limpio):
        return "confirma"
    return None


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


def _resumen_de(tarea: Task) -> tuple[str, date, time | None, time | None]:
    return (tarea.titulo, tarea.fecha, tarea.hora, tarea.hora_fin)


def _nuevos_valores(
    tarea: Task, cambio: gestion.Gestion
) -> tuple[str, date, time | None, time | None]:
    """Lo que queda despues del cambio. Mover la hora conserva la duracion."""
    titulo = cambio.titulo or tarea.titulo
    fecha = cambio.fecha or tarea.fecha
    hora = cambio.hora or tarea.hora
    hora_fin = cambio.hora_fin
    if hora_fin is None and tarea.hora_fin is not None:
        if cambio.hora is not None and tarea.hora is not None:
            duracion = datetime.combine(fecha, tarea.hora_fin) - datetime.combine(fecha, tarea.hora)
            fin = datetime.combine(fecha, cambio.hora) + duracion
            hora_fin = fin.time() if fin.date() == fecha else None
        else:
            hora_fin = tarea.hora_fin
    if hora is None or (hora_fin is not None and hora_fin <= hora):
        hora_fin = None
    return titulo, fecha, hora, hora_fin


async def _proponer_cambio(
    session: Session, user: User, texto: str, llm: LLMProvider, ahora: datetime
) -> str | None:
    """HU-11 / HU-12: entiende el pedido y muestra el cambio. None si no era eso."""
    agenda = repo.tareas_agendadas(session, user.id, desde=ahora.date())
    if not agenda:
        return None

    items = [
        gestion.ItemAgenda(
            id=t.id, titulo=t.titulo, fecha=t.fecha, hora=t.hora, hora_fin=t.hora_fin
        )
        for t in agenda
    ]
    pedido = await gestion.interpretar(texto, llm, ahora, items)

    if pedido.accion == "ninguna":
        return None
    if pedido.accion == "no_encontrada":
        return mensajes.no_encontrada([_resumen_de(t) for t in agenda])
    if pedido.accion == "falta_cambio":
        return mensajes.FALTA_CAMBIO

    tarea = next(t for t in agenda if t.id == pedido.tarea_id)
    if pedido.accion == "cancelar":
        repo.save_cambio(session, user.id, tarea.id, "cancelar")
        return mensajes.propuesta_cancelacion(*_resumen_de(tarea))

    titulo, fecha, hora, hora_fin = _nuevos_valores(tarea, pedido)
    repo.save_cambio(
        session,
        user.id,
        tarea.id,
        "modificar",
        titulo=titulo,
        fecha=fecha,
        hora=hora,
        hora_fin=hora_fin,
    )
    return mensajes.propuesta_modificacion(_resumen_de(tarea), (titulo, fecha, hora, hora_fin))


async def _aplicar_cambio(
    session: Session, user: User, cambio: TaskChange, calendar: CalendarProvider, settings: Settings
) -> str:
    tarea = session.get(Task, cambio.task_id)
    if tarea is None or tarea.estado != EstadoTarea.CONFIRMADA:
        repo.descartar_cambios(session, user.id)
        return mensajes.no_encontrada(
            [_resumen_de(t) for t in repo.tareas_agendadas(session, user.id, desde=date.today())]
        )

    refresh = _refresh_token(session, user, settings)
    if refresh is None:
        return _pedir_vinculacion(user, tarea, settings)

    try:
        if cambio.accion == "cancelar":
            if tarea.google_event_id:
                await calendar.borrar_evento(refresh, tarea.google_event_id)
        else:
            evento = EventoCalendario(
                titulo=cambio.titulo or tarea.titulo,
                fecha=cambio.fecha or tarea.fecha,
                hora=cambio.hora,
                hora_fin=cambio.hora_fin,
                descripcion=tarea.descripcion,
            )
            await calendar.actualizar_evento(
                refresh, tarea.google_event_id or "", evento, zona_horaria=settings.zona_horaria
            )
    except CalendarAuthError:
        # El cambio se queda pendiente: al volver a vincular, su "si" lo aplica.
        repo.delete_google_token(session, user.id)
        return _pedir_vinculacion(user, tarea, settings, perdido=True)
    except CalendarError:
        logger.warning("fallo Google Calendar al cambiar para el usuario %s", user.wa_hash[:8])
        return mensajes.ERROR_CALENDARIO

    repo.descartar_cambios(session, user.id)
    if cambio.accion == "cancelar":
        repo.cancelar_tarea(session, tarea.id)
        return mensajes.CANCELADA

    repo.modificar_tarea(
        session,
        tarea.id,
        titulo=cambio.titulo,
        fecha=cambio.fecha,
        hora=cambio.hora,
        hora_fin=cambio.hora_fin,
    )
    if cambio.hora_fin is None and tarea.hora_fin is not None:
        tarea.hora_fin = None
        session.commit()
    return mensajes.MODIFICADA


async def atender(
    session: Session,
    user: User,
    texto: str,
    llm: LLMProvider,
    calendar: CalendarProvider,
    settings: Settings,
    ahora: datetime,
) -> str | None:
    cambio = repo.get_cambio_vigente(session, user.id, settings.minutos_para_confirmar)
    if cambio is not None:
        respuesta = _respuesta_a_propuesta(texto)
        if respuesta == "confirma":
            return await _aplicar_cambio(session, user, cambio, calendar, settings)
        repo.descartar_cambios(session, user.id)
        if respuesta == "rechaza":
            return mensajes.CAMBIO_DESCARTADO
        # Otra cosa: el cambio se abandona y el mensaje sigue como uno nuevo.

    pendiente = repo.get_propuesta_vigente(session, user.id, settings.minutos_para_confirmar)

    if pendiente is not None:
        respuesta = _respuesta_a_propuesta(texto)
        if respuesta == "confirma":
            return await _registrar(session, user, pendiente, calendar, settings)
        if respuesta == "rechaza":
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
    else:
        if gestion.podria_ser_gestion(texto):
            respuesta_cambio = await _proponer_cambio(session, user, texto, llm, ahora)
            if respuesta_cambio is not None:
                return respuesta_cambio
        if not extractor.podria_ser_tarea(texto):
            return None
        extraida = await extractor.extraer(texto, llm, ahora)

    if not extraida.es_tarea:
        return None
    return _proponer(session, user, extraida, settings)
