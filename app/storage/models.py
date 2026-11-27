"""Tablas del historial (HU-02), de crisis (HU-07, PU-08) y de tareas (HU-08 a HU-13)."""

from datetime import UTC, date, datetime, time
from enum import StrEnum

from sqlalchemy import Date, DateTime, Enum, ForeignKey, String, Text, Time
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class EstadoOnboarding(StrEnum):
    NUEVO = "NUEVO"
    PRESENTADO = "PRESENTADO"
    PRIVACIDAD_MOSTRADA = "PRIVACIDAD_MOSTRADA"
    ACEPTADO = "ACEPTADO"
    RECHAZADO = "RECHAZADO"


class EstadoTarea(StrEnum):
    PROPUESTA = "PROPUESTA"  # entendida, esperando el "si" de la persona
    CONFIRMADA = "CONFIRMADA"  # ya esta en su Google Calendar
    DESCARTADA = "DESCARTADA"
    CANCELADA = "CANCELADA"  # estuvo en el calendario y la persona la cancelo (HU-12)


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
    # El numero cifrado con TOKEN_SECRET, solo para poder escribirle primero
    # (recordatorios, HU-13). Se guarda recien despues del consentimiento.
    wa_cifrado: Mapped[str | None] = mapped_column(Text, default=None)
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


class GoogleCredential(Base):
    """Permiso de un usuario sobre su Google Calendar.

    Va en una tabla aparte y no como columna de `users` para que las bases que
    ya existen no necesiten migracion: `create_all` la crea sola.
    El refresh token se guarda cifrado (ver app/calendar/seguridad.py).
    """

    __tablename__ = "google_credentials"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    refresh_token_cifrado: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)


class Task(Base):
    """Una tarea o compromiso que la persona pidio agendar.

    `fecha` y `hora` son hora local del estudiante, tal como las dijo. La zona
    horaria se agrega recien al hablar con Google.
    """

    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    titulo: Mapped[str] = mapped_column(String(120))
    descripcion: Mapped[str | None] = mapped_column(Text, default=None)
    fecha: Mapped[date] = mapped_column(Date)
    hora: Mapped[time | None] = mapped_column(Time, default=None)
    hora_fin: Mapped[time | None] = mapped_column(Time, default=None)
    estado: Mapped[EstadoTarea] = mapped_column(Enum(EstadoTarea), default=EstadoTarea.PROPUESTA)
    google_event_id: Mapped[str | None] = mapped_column(String(255), default=None)
    recordatorio_enviado_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)


class TaskChange(Base):
    """Un cambio pedido sobre una tarea ya agendada, esperando el "si" (HU-11, HU-12).

    accion es "modificar" o "cancelar". En una modificacion, los campos en NULL
    son los que no cambian.
    """

    __tablename__ = "task_changes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"))
    accion: Mapped[str] = mapped_column(String(16))
    titulo: Mapped[str | None] = mapped_column(String(120), default=None)
    fecha: Mapped[date | None] = mapped_column(Date, default=None)
    hora: Mapped[time | None] = mapped_column(Time, default=None)
    hora_fin: Mapped[time | None] = mapped_column(Time, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)
