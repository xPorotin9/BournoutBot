"""Google Calendar por HTTP (HU-10, RF-0009).

Se usa `httpx` directo en vez del SDK de Google: son tres llamadas y asi no se
agrega una dependencia pesada.

    1. auth_url()            enlace a la pantalla de permiso
    2. canjear_codigo()      codigo del callback -> refresh token (una sola vez)
    3. crear_evento()        refresh token -> access token -> evento
    4. actualizar_evento()   mover o renombrar un evento (HU-11)
    5. borrar_evento()       cancelarlo (HU-12)

El access token dura una hora y no se guarda: se pide uno nuevo cada vez. Para
el volumen del piloto eso es una llamada extra por evento y ahorra tener que
manejar vencimientos.
"""

from datetime import datetime, timedelta
from urllib.parse import urlencode

import httpx

from app.calendar.base import (
    CalendarAuthError,
    CalendarError,
    CalendarProvider,
    EventoCalendario,
)

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
SCOPE = "https://www.googleapis.com/auth/calendar.events"

DURACION = timedelta(hours=1)


class GoogleCalendar(CalendarProvider):
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        timeout: float = 10.0,
    ) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._redirect_uri = redirect_uri
        self._timeout = timeout
        self._http: httpx.AsyncClient | None = None

    @property
    def http(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(timeout=self._timeout)
        return self._http

    def auth_url(self, state: str) -> str:
        parametros = {
            "client_id": self._client_id,
            "redirect_uri": self._redirect_uri,
            "response_type": "code",
            "scope": SCOPE,
            "state": state,
            # Sin estas dos Google no devuelve refresh token, o lo devuelve
            # solo la primera vez que la persona autoriza.
            "access_type": "offline",
            "prompt": "consent",
        }
        return f"{AUTH_URL}?{urlencode(parametros)}"

    async def _pedir_token(self, datos: dict[str, str]) -> dict:
        try:
            r = await self.http.post(
                TOKEN_URL,
                data={
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                    **datos,
                },
            )
        except httpx.HTTPError as exc:
            raise CalendarError("no se pudo contactar a Google") from exc

        if r.status_code >= 400:
            codigo = _codigo_de_error(r)
            if codigo == "invalid_grant":
                # Codigo vencido, o permiso revocado por la persona.
                raise CalendarAuthError("Google rechazo la autorizacion (invalid_grant)")
            # invalid_client y similares son un problema de configuracion del
            # servidor, no del usuario: no hay que pedirle que vuelva a vincular.
            raise CalendarError(
                f"Google respondio {r.status_code} al pedir el token ({codigo or 'sin codigo'})"
            )
        return r.json()

    async def canjear_codigo(self, code: str) -> str:
        cuerpo = await self._pedir_token(
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self._redirect_uri,
            }
        )
        refresh = cuerpo.get("refresh_token")
        if not refresh:
            raise CalendarAuthError("Google no entrego un refresh token")
        return refresh

    async def _access_token(self, refresh_token: str) -> str:
        cuerpo_token = await self._pedir_token(
            {"grant_type": "refresh_token", "refresh_token": refresh_token}
        )
        access = cuerpo_token.get("access_token")
        if not access:
            raise CalendarAuthError("Google no entrego un access token")
        return access

    async def crear_evento(
        self, refresh_token: str, evento: EventoCalendario, *, zona_horaria: str
    ) -> str:
        access = await self._access_token(refresh_token)

        try:
            r = await self.http.post(
                EVENTS_URL,
                headers={"Authorization": f"Bearer {access}"},
                json=_payload(evento, zona_horaria),
            )
        except httpx.HTTPError as exc:
            raise CalendarError("no se pudo contactar a Google Calendar") from exc

        _revisar(r)
        return str(r.json().get("id", ""))

    async def actualizar_evento(
        self, refresh_token: str, evento_id: str, evento: EventoCalendario, *, zona_horaria: str
    ) -> None:
        access = await self._access_token(refresh_token)
        try:
            r = await self.http.patch(
                f"{EVENTS_URL}/{evento_id}",
                headers={"Authorization": f"Bearer {access}"},
                json=_payload(evento, zona_horaria),
            )
        except httpx.HTTPError as exc:
            raise CalendarError("no se pudo contactar a Google Calendar") from exc
        _revisar(r)

    async def borrar_evento(self, refresh_token: str, evento_id: str) -> None:
        access = await self._access_token(refresh_token)
        try:
            r = await self.http.delete(
                f"{EVENTS_URL}/{evento_id}",
                headers={"Authorization": f"Bearer {access}"},
            )
        except httpx.HTTPError as exc:
            raise CalendarError("no se pudo contactar a Google Calendar") from exc
        if r.status_code in (404, 410):
            # Ya no estaba (la persona lo borro a mano): el resultado es el buscado.
            return
        _revisar(r)

    async def aclose(self) -> None:
        if self._http is not None:
            await self._http.aclose()
            self._http = None


def _revisar(r: httpx.Response) -> None:
    # 403 tambien lo usa Google para limites de uso; solo es un problema de
    # permiso si lo dice (pasa cuando la persona desmarca la casilla del
    # calendario en la pantalla de consentimiento).
    if r.status_code == 401 or (r.status_code == 403 and "insufficient" in r.text.lower()):
        raise CalendarAuthError("Google Calendar rechazo el permiso")
    if r.status_code >= 400:
        raise CalendarError(f"Google Calendar respondio {r.status_code}")


def _codigo_de_error(r: httpx.Response) -> str:
    try:
        cuerpo = r.json()
    except ValueError:
        return ""
    return str(cuerpo.get("error", "")) if isinstance(cuerpo, dict) else ""


def _payload(evento: EventoCalendario, zona_horaria: str) -> dict:
    cuerpo: dict = {"summary": evento.titulo}
    if evento.descripcion:
        cuerpo["description"] = evento.descripcion

    if evento.hora is None:
        # Evento de todo el dia: Google pide el fin como el dia siguiente.
        cuerpo["start"] = {"date": evento.fecha.isoformat()}
        cuerpo["end"] = {"date": (evento.fecha + timedelta(days=1)).isoformat()}
        return cuerpo

    inicio = datetime.combine(evento.fecha, evento.hora)
    if evento.hora_fin is not None and evento.hora_fin > evento.hora:
        fin = datetime.combine(evento.fecha, evento.hora_fin)
    else:
        fin = inicio + DURACION
    # La hora va "de pared" mas la zona: Google hace la conversion. Asi no hay
    # que cargar reglas de zona horaria en el servidor.
    cuerpo["start"] = {"dateTime": inicio.isoformat(timespec="seconds"), "timeZone": zona_horaria}
    cuerpo["end"] = {"dateTime": fin.isoformat(timespec="seconds"), "timeZone": zona_horaria}
    return cuerpo
