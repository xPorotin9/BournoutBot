"""Tablas del historial (HU-02) y del registro de crisis (HU-07, PU-08)."""

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class EstadoOnboarding(StrEnum):
    NUEVO = "NUEVO"
    PRESENTADO = "PRESENTADO"
    PRIVACIDAD_MOSTRADA = "PRIVACIDAD_MOSTRADA"
    ACEPTADO = "ACEPTADO"
    RECHAZADO = "RECHAZADO"


def _ahora() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Nunca el numero en claro: solo su hash (RNF-0003).
    wa_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    estado_onboarding: Mapped[EstadoOnboarding] = mapped_column(
        Enum(EstadoOnboarding), default=EstadoOnboarding.NUEVO
    )
    consentimiento_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    rol: Mapped[str] = mapped_column(String(16))
    texto: Mapped[str] = mapped_column(Text)
    emocion: Mapped[str | None] = mapped_column(String(32), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)


class CrisisEvent(Base):
    """Un evento de crisis guarda quien y cuando. Nunca que dijo la persona.

    No hay -ni debe haber- columna de texto aqui: es el compromiso de
    privacidad del RNF-0003 y lo que verifica el caso PU-08.
    """

    __tablename__ = "crisis_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    tipo_senal: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)
