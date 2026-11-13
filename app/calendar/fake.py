"""Doble de prueba del calendario. Ninguna prueba llama a Google."""

from app.calendar.base import (
    CalendarAuthError,
    CalendarError,
    CalendarProvider,
    EventoCalendario,
)


class FakeCalendar(CalendarProvider):
    def __init__(self) -> None:
        self.eventos: list[tuple[str, EventoCalendario, str]] = []
        self.codigos_canjeados: list[str] = []
        self.refresh_token = "refresh-de-prueba"
        self._fallo: Exception | None = None

    def fallar_con_permiso_revocado(self) -> None:
        self._fallo = CalendarAuthError("permiso revocado (simulado)")

    def fallar_con_error(self) -> None:
        self._fallo = CalendarError("calendario caido (simulado)")

    def recuperar(self) -> None:
        self._fallo = None

    def auth_url(self, state: str) -> str:
        return f"https://calendario.falso/permiso?state={state}"

    async def canjear_codigo(self, code: str) -> str:
        if self._fallo is not None:
            raise self._fallo
        self.codigos_canjeados.append(code)
        return self.refresh_token

    async def crear_evento(
        self, refresh_token: str, evento: EventoCalendario, *, zona_horaria: str
    ) -> str:
        if self._fallo is not None:
            raise self._fallo
        self.eventos.append((refresh_token, evento, zona_horaria))
        return f"evento-{len(self.eventos)}"
