"""Operaciones sobre el historial (HU-02) y los consentimientos (HU-03)."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.storage.models import CrisisEvent, EstadoOnboarding, Message, User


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
