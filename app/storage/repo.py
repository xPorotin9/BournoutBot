"""Operaciones sobre historial (HU-02), consentimientos (HU-03) y tareas (HU-08 a HU-10)."""

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.storage.models import (
    CrisisEvent,
    EstadoOnboarding,
    EstadoTarea,
    GoogleCredential,
    Message,
    Task,
    User,
)


def get_or_create_user(session: Session, wa_hash: str) -> User:
    user = session.scalar(select(User).where(User.wa_hash == wa_hash))
    if user is None:
        user = User(wa_hash=wa_hash, estado_onboarding=EstadoOnboarding.NUEVO)
        session.add(user)
        session.commit()
    return user


def set_estado_onboarding(session: Session, user_id: int, estado: EstadoOnboarding) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise ValueError(f"no existe el usuario {user_id}")
    user.estado_onboarding = estado
    session.commit()
    return user


def registrar_consentimiento(session: Session, user_id: int) -> User:
    """PU-03: deja constancia de que acepto, con fecha y hora."""
    user = session.get(User, user_id)
    if user is None:
        raise ValueError(f"no existe el usuario {user_id}")
    user.estado_onboarding = EstadoOnboarding.ACEPTADO
    user.consentimiento_at = datetime.now(UTC)
    session.commit()
    return user


def save_message(
    session: Session,
    user_id: int,
    rol: str,
    texto: str,
    emocion: str | None = None,
) -> Message:
    mensaje = Message(user_id=user_id, rol=rol, texto=texto, emocion=emocion)
    session.add(mensaje)
    session.commit()
    return mensaje


def get_recent_history(session: Session, user_id: int, n: int) -> list[Message]:
    """Los ultimos n mensajes del usuario, del mas antiguo al mas reciente.

    Se ordena por id y no por fecha: dos mensajes guardados en el mismo
    milisegundo tendrian la misma fecha y el orden quedaria indefinido.
    """
    filas = session.scalars(
        select(Message).where(Message.user_id == user_id).order_by(Message.id.desc()).limit(n)
    ).all()
    return list(reversed(filas))


def save_crisis_event(session: Session, user_id: int, tipo_senal: str) -> CrisisEvent:
    """PU-08: registra la señal, nunca el mensaje que la produjo."""
    evento = CrisisEvent(user_id=user_id, tipo_senal=tipo_senal)
    session.add(evento)
    session.commit()
    return evento


def get_crisis_events(session: Session, user_id: int) -> list[CrisisEvent]:
    return list(
        session.scalars(
            select(CrisisEvent).where(CrisisEvent.user_id == user_id).order_by(CrisisEvent.id)
        ).all()
    )


# --- Google Calendar --------------------------------------------------------


def get_google_token(session: Session, user_id: int) -> str | None:
    """El refresh token cifrado, o None si la persona no ha vinculado su cuenta."""
    return session.scalar(
        select(GoogleCredential.refresh_token_cifrado).where(GoogleCredential.user_id == user_id)
    )


def save_google_token(session: Session, user_id: int, token_cifrado: str) -> None:
    cred = session.scalar(select(GoogleCredential).where(GoogleCredential.user_id == user_id))
    if cred is None:
        session.add(GoogleCredential(user_id=user_id, refresh_token_cifrado=token_cifrado))
    else:
        cred.refresh_token_cifrado = token_cifrado
    session.commit()


def delete_google_token(session: Session, user_id: int) -> None:
    cred = session.scalar(select(GoogleCredential).where(GoogleCredential.user_id == user_id))
    if cred is not None:
        session.delete(cred)
        session.commit()


# --- Tareas ------------------------------------------------------------------


def save_propuesta(
    session: Session,
    user_id: int,
    *,
    titulo: str,
    fecha: date,
    hora: time | None = None,
    hora_fin: time | None = None,
    descripcion: str | None = None,
) -> Task:
    """Guarda lo que se entendio, a la espera del "si" (HU-09).

    Solo puede haber una propuesta viva por usuario: asi un "si" nunca es
    ambiguo. La anterior, si habia, se descarta.
    """
    session.execute(
        update(Task)
        .where(Task.user_id == user_id, Task.estado == EstadoTarea.PROPUESTA)
        .values(estado=EstadoTarea.DESCARTADA)
    )
    tarea = Task(
        user_id=user_id,
        titulo=titulo,
        fecha=fecha,
        hora=hora,
        hora_fin=hora_fin,
        descripcion=descripcion,
    )
    session.add(tarea)
    session.commit()
    return tarea


def get_propuesta_vigente(session: Session, user_id: int, minutos: int) -> Task | None:
    """La propuesta que espera respuesta, si no paso demasiado tiempo (CU-08 FA-02)."""
    limite = datetime.now(UTC) - timedelta(minutes=minutos)
    return session.scalar(
        select(Task)
        .where(
            Task.user_id == user_id,
            Task.estado == EstadoTarea.PROPUESTA,
            Task.created_at >= limite,
        )
        .order_by(Task.id.desc())
        .limit(1)
    )


def confirmar_tarea(session: Session, tarea_id: int, google_event_id: str) -> None:
    tarea = session.get(Task, tarea_id)
    if tarea is None:
        raise ValueError(f"no existe la tarea {tarea_id}")
    tarea.estado = EstadoTarea.CONFIRMADA
    tarea.google_event_id = google_event_id
    session.commit()


def descartar_tarea(session: Session, tarea_id: int) -> None:
    tarea = session.get(Task, tarea_id)
    if tarea is None:
        raise ValueError(f"no existe la tarea {tarea_id}")
    tarea.estado = EstadoTarea.DESCARTADA
    session.commit()
