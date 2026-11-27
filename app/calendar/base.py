"""Interfaz unica de acceso al calendario.

Misma idea que `LLMProvider`: el modulo de tareas habla con `CalendarProvider`
y no sabe que detras esta Google. En las pruebas se usa `FakeCalendar`, asi
ninguna prueba toca la API real.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, time


@dataclass(frozen=True)
class EventoCalendario:
    titulo: str
    fecha: date
    hora: time | None = None
    hora_fin: time | None = None
    descripcion: str | None = None


class CalendarError(Exception):
    """El calendario no pudo atender la peticion. Se puede reintentar."""


class CalendarAuthError(CalendarError):
    """El permiso ya no sirve: el usuario tiene que volver a vincular."""


class CalendarProvider(ABC):
    @abstractmethod
    def auth_url(self, state: str) -> str:
        """Enlace de la pantalla de permiso del proveedor."""

    @abstractmethod
    async def canjear_codigo(self, code: str) -> str:
        """Cambia el codigo del callback por un refresh token."""

    @abstractmethod
    async def crear_evento(
        self, refresh_token: str, evento: EventoCalendario, *, zona_horaria: str
    ) -> str:
        """Crea el evento y devuelve su id en el calendario."""

    @abstractmethod
    async def actualizar_evento(
        self, refresh_token: str, evento_id: str, evento: EventoCalendario, *, zona_horaria: str
    ) -> None:
        """Reemplaza fecha, hora y titulo de un evento ya creado (HU-11)."""

    @abstractmethod
    async def borrar_evento(self, refresh_token: str, evento_id: str) -> None:
        """Borra un evento. Si ya no existia, no es un error (HU-12)."""
