"""Sprint 3 - modificar y cancelar eventos en Google Calendar (HU-11, HU-12)."""

from datetime import date, time
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from app.calendar.base import CalendarAuthError, CalendarError, EventoCalendario
from app.calendar.fake import FakeCalendar
from app.calendar.google import GoogleCalendar
from tests.calendar.test_google import REDIRECT, _respuesta


def _google(*, token: MagicMock, patch=None, delete=None) -> tuple[GoogleCalendar, MagicMock]:
    http = MagicMock()
    http.post = AsyncMock(return_value=token)
    http.patch = AsyncMock(side_effect=patch) if patch is not None else AsyncMock()
    http.delete = AsyncMock(side_effect=delete) if delete is not None else AsyncMock()
    g = GoogleCalendar(client_id="ID", client_secret="SECRETO", redirect_uri=REDIRECT)
    g._http = http
    return g, http


TOKEN = _respuesta(200, {"access_token": "AT"})
NUEVO = EventoCalendario(
    titulo="Parcial de cálculo", fecha=date(2026, 12, 4), hora=time(17, 0), hora_fin=time(19, 0)
)


# --- actualizar (HU-11) ------------------------------------------------------


async def test_actualizar_envia_el_evento_completo_al_id_guardado():
    g, http = _google(token=TOKEN, patch=[_respuesta(200, {"id": "ev-1"})])

    await g.actualizar_evento("RT", "ev-1", NUEVO, zona_horaria="America/Lima")

    llamada = http.patch.call_args
    assert llamada.args[0].endswith("/events/ev-1")
    assert llamada.kwargs["headers"]["Authorization"] == "Bearer AT"
    cuerpo = llamada.kwargs["json"]
    assert cuerpo["summary"] == "Parcial de cálculo"
    assert cuerpo["start"] == {"dateTime": "2026-12-04T17:00:00", "timeZone": "America/Lima"}
    assert cuerpo["end"] == {"dateTime": "2026-12-04T19:00:00", "timeZone": "America/Lima"}


async def test_actualizar_con_permiso_revocado_pide_reautorizar():
    g, _ = _google(token=TOKEN, patch=[_respuesta(401, {"error": "x"})])

    with pytest.raises(CalendarAuthError):
        await g.actualizar_evento("RT", "ev-1", NUEVO, zona_horaria="America/Lima")


async def test_actualizar_un_evento_que_ya_no_existe_es_un_error():
    """Si la persona lo borro a mano en su calendario, no hay nada que mover."""
    g, _ = _google(token=TOKEN, patch=[_respuesta(404, {"error": "notFound"})])

    with pytest.raises(CalendarError):
        await g.actualizar_evento("RT", "ev-1", NUEVO, zona_horaria="America/Lima")


async def test_actualizar_sin_red_es_un_error_que_se_puede_reintentar():
    g, _ = _google(token=TOKEN, patch=httpx.ConnectError("sin red"))

    with pytest.raises(CalendarError):
        await g.actualizar_evento("RT", "ev-1", NUEVO, zona_horaria="America/Lima")


# --- borrar (HU-12) ----------------------------------------------------------


async def test_borrar_llama_a_google_con_el_id_guardado():
    g, http = _google(token=TOKEN, delete=[_respuesta(204, {})])

    await g.borrar_evento("RT", "ev-1")

    llamada = http.delete.call_args
    assert llamada.args[0].endswith("/events/ev-1")
    assert llamada.kwargs["headers"]["Authorization"] == "Bearer AT"


@pytest.mark.parametrize("status", [404, 410])
async def test_borrar_un_evento_que_ya_no_existe_no_es_error(status):
    """Si ya no esta en el calendario, el resultado es el que se queria."""
    g, _ = _google(token=TOKEN, delete=[_respuesta(status, {})])

    await g.borrar_evento("RT", "ev-1")


async def test_borrar_con_permiso_revocado_pide_reautorizar():
    g, _ = _google(token=TOKEN, delete=[_respuesta(401, {})])

    with pytest.raises(CalendarAuthError):
        await g.borrar_evento("RT", "ev-1")


async def test_borrar_con_google_caido_es_un_error():
    g, _ = _google(token=TOKEN, delete=[_respuesta(500, {})])

    with pytest.raises(CalendarError):
        await g.borrar_evento("RT", "ev-1")


# --- doble de prueba ---------------------------------------------------------


async def test_el_calendario_falso_registra_cambios_y_borrados():
    cal = FakeCalendar()

    await cal.actualizar_evento("RT", "ev-1", NUEVO, zona_horaria="America/Lima")
    await cal.borrar_evento("RT", "ev-2")

    assert cal.actualizados == [("ev-1", NUEVO)]
    assert cal.borrados == ["ev-2"]


async def test_el_calendario_falso_puede_fallar_al_cambiar():
    cal = FakeCalendar()
    cal.fallar_con_error()

    with pytest.raises(CalendarError):
        await cal.borrar_evento("RT", "ev-1")
