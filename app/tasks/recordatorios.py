"""Recordatorios de compromisos agendados (HU-13).

Un servicio externo (cron-job.org) llama a GET /recordatorios cada 10 minutos;
esa misma visita mantiene despierto el servidor gratuito de Render. En cada
llamada se avisa por WhatsApp de lo que empieza dentro de la proxima hora.

    con hora          se avisa cuando falta una hora o menos
    de todo el dia    se avisa ese mismo dia desde las 7 de la manana

Cada compromiso se recuerda una sola vez. Si cambia de hora (HU-11), la marca
se borra y se vuelve a recordar.

Dos limites que vienen de afuera:

- Para escribirle primero hace falta el numero. Se guarda cifrado y solo
  despues del consentimiento; sin numero no hay recordatorio.
- WhatsApp solo deja escribir libremente dentro de las 24 horas desde el
  ultimo mensaje de la persona. Fuera de esa ventana el envio falla, la tarea
  no se marca y se reintenta en la siguiente llamada hasta que empiece.
"""

import logging
from datetime import datetime, time, timedelta
from typing import Protocol

from sqlalchemy.orm import Session

from app.calendar import seguridad
from app.config import Settings
from app.storage import repo
from app.storage.models import Task, User
from app.tasks import mensajes

logger = logging.getLogger(__name__)

HORA_AVISO_TODO_EL_DIA = time(7, 0)


class EnviaMensajes(Protocol):
    async def send_text(self, to: str, texto: str) -> bool: ...


def debe_recordarse(tarea: Task, ahora: datetime, anticipacion: timedelta) -> bool:
    """`ahora` es la hora local del estudiante, sin zona."""
    if tarea.hora is None:
        return tarea.fecha == ahora.date() and ahora.time() >= HORA_AVISO_TODO_EL_DIA
    inicio = datetime.combine(tarea.fecha, tarea.hora)
    return ahora < inicio <= ahora + anticipacion


def _numero(user: User, settings: Settings) -> str | None:
    if not user.wa_cifrado:
        return None
    try:
        return seguridad.descifrar(user.wa_cifrado, settings.token_secret)
    except seguridad.TokenIlegible:
        logger.warning("numero ilegible para el usuario %s", user.wa_hash[:8])
        return None


async def enviar_pendientes(
    session: Session, wa: EnviaMensajes, settings: Settings, ahora: datetime
) -> int:
    """Envia los recordatorios que tocan ahora y devuelve cuantos salieron."""
    anticipacion = timedelta(minutes=settings.minutos_anticipacion_recordatorio)
    candidatas = repo.tareas_por_recordar(
        session, desde=ahora.date(), hasta=(ahora + anticipacion).date()
    )

    enviados = 0
    for tarea in candidatas:
        if not debe_recordarse(tarea, ahora, anticipacion):
            continue
        user = session.get(User, tarea.user_id)
        numero = _numero(user, settings) if user is not None else None
        if numero is None:
            continue
        texto = mensajes.recordatorio(tarea.titulo, tarea.fecha, tarea.hora, tarea.hora_fin, ahora)
        if await wa.send_text(numero, texto):
            repo.marcar_recordatorio(session, tarea.id)
            enviados += 1
    return enviados
