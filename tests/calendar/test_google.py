"""Sprint 3 - cliente de Google Calendar (HU-10, RF-0009). Nunca llama a Google."""

from datetime import date, time
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.calendar.base import CalendarAuthError, CalendarError, EventoCalendario
from app.calendar.google import GoogleCalendar

REDIRECT = "http://localhost:8000/oauth/google/callback"


def _respuesta(status: int, cuerpo: dict) -> MagicMock:
    r = MagicMock()
    r.status_code = status
    r.json.return_value = cuerpo
    r.text = str(cuerpo)
    return r


def _google(*respuestas: MagicMock) -> tuple[GoogleCalendar, MagicMock]:
    http = MagicMock()
    http.post = AsyncMock(side_effect=list(respuestas))
    g = GoogleCalendar(client_id="ID", client_secret="SECRETO", redirect_uri=REDIRECT)
    g._http = http
    return g, http


EXAMEN = EventoCalendario(
    titulo="Examen de cálculo",
    fecha=date(2026, 11, 20),
    hora=time(10, 0),
    descripcion="Unidad 3",
)


# --- enlace de autorizacion ------------------------------------------------


def test_el_enlace_pide_solo_el_permiso_de_eventos_y_acceso_sin_conexion():
    g, _ = _google()

    q = parse_qs(urlparse(g.auth_url("state-123")).query)

    assert q["client_id"] == ["ID"]
    assert q["redirect_uri"] == [REDIRECT]
    assert q["scope"] == ["https://www.googleapis.com/auth/calendar.events"]
    assert q["state"] == ["state-123"]
    # Sin estas dos Google no entrega el refresh token.
    assert q["access_type"] == ["offline"]
    assert q["prompt"] == ["consent"]


# --- canje del codigo ------------------------------------------------------


async def test_canjea_el_codigo_por_un_refresh_token():
    g, http = _google(_respuesta(200, {"access_token": "AT", "refresh_token": "RT"}))

    assert await g.canjear_codigo("CODIGO") == "RT"

    datos = http.post.call_args.kwargs["data"]
    assert datos["grant_type"] == "authorization_code"
    assert datos["code"] == "CODIGO"
    assert datos["client_secret"] == "SECRETO"


async def test_si_google_rechaza_el_codigo_es_un_error_de_autorizacion():
    g, _ = _google(_respuesta(400, {"error": "invalid_grant"}))

    with pytest.raises(CalendarAuthError):
        await g.canjear_codigo("CODIGO-VIEJO")


async def test_sin_refresh_token_en_la_respuesta_tambien_es_error():
    g, _ = _google(_respuesta(200, {"access_token": "AT"}))

    with pytest.raises(CalendarAuthError):
        await g.canjear_codigo("CODIGO")


# --- crear evento ----------------------------------------------------------


async def test_crea_el_evento_con_hora_de_lima_y_una_hora_de_duracion():
    g, http = _google(
        _respuesta(200, {"access_token": "AT"}),
        _respuesta(200, {"id": "evento-1"}),
    )

    evento_id = await g.crear_evento("RT", EXAMEN, zona_horaria="America/Lima")

    assert evento_id == "evento-1"
    llamada = http.post.call_args_list[1]
    assert "calendars/primary/events" in llamada.args[0]
    assert llamada.kwargs["headers"]["Authorization"] == "Bearer AT"
    cuerpo = llamada.kwargs["json"]
    assert cuerpo["summary"] == "Examen de cálculo"
    assert cuerpo["description"] == "Unidad 3"
    assert cuerpo["start"] == {"dateTime": "2026-11-20T10:00:00", "timeZone": "America/Lima"}
    assert cuerpo["end"] == {"dateTime": "2026-11-20T11:00:00", "timeZone": "America/Lima"}


async def test_un_evento_de_las_23_30_termina_al_dia_siguiente():
    tarde = EventoCalendario(titulo="Entrega", fecha=date(2026, 11, 20), hora=time(23, 30))
    g, http = _google(_respuesta(200, {"access_token": "AT"}), _respuesta(200, {"id": "e"}))

    await g.crear_evento("RT", tarde, zona_horaria="America/Lima")

    cuerpo = http.post.call_args_list[1].kwargs["json"]
    assert cuerpo["end"]["dateTime"] == "2026-11-21T00:30:00"


async def test_sin_hora_se_crea_un_evento_de_todo_el_dia():
    entrega = EventoCalendario(titulo="Entrega de informe", fecha=date(2026, 11, 20))
    g, http = _google(_respuesta(200, {"access_token": "AT"}), _respuesta(200, {"id": "e"}))

    await g.crear_evento("RT", entrega, zona_horaria="America/Lima")

    cuerpo = http.post.call_args_list[1].kwargs["json"]
    assert cuerpo["start"] == {"date": "2026-11-20"}
    assert cuerpo["end"] == {"date": "2026-11-21"}
    assert "description" not in cuerpo


async def test_si_el_permiso_fue_revocado_avisa_que_hay_que_reautorizar():
    """CU-09 FA-01: el refresh token ya no sirve."""
    g, _ = _google(_respuesta(400, {"error": "invalid_grant"}))

    with pytest.raises(CalendarAuthError):
        await g.crear_evento("RT-REVOCADO", EXAMEN, zona_horaria="America/Lima")


async def test_si_calendar_responde_401_tambien_hay_que_reautorizar():
    g, _ = _google(_respuesta(200, {"access_token": "AT"}), _respuesta(401, {"error": {}}))

    with pytest.raises(CalendarAuthError):
        await g.crear_evento("RT", EXAMEN, zona_horaria="America/Lima")


async def test_un_403_por_permiso_insuficiente_tambien_pide_reautorizar():
    """La persona puede desmarcar el calendario en la pantalla de Google."""
    cuerpo = {"error": {"errors": [{"reason": "insufficientPermissions"}]}}
    g, _ = _google(_respuesta(200, {"access_token": "AT"}), _respuesta(403, cuerpo))

    with pytest.raises(CalendarAuthError):
        await g.crear_evento("RT", EXAMEN, zona_horaria="America/Lima")


async def test_un_403_por_limite_de_uso_no_borra_el_permiso():
    cuerpo = {"error": {"errors": [{"reason": "rateLimitExceeded"}]}}
    g, _ = _google(_respuesta(200, {"access_token": "AT"}), _respuesta(403, cuerpo))

    with pytest.raises(CalendarError) as info:
        await g.crear_evento("RT", EXAMEN, zona_horaria="America/Lima")
    assert not isinstance(info.value, CalendarAuthError)


async def test_un_client_secret_mal_puesto_no_se_confunde_con_permiso_revocado():
    """Si el .env esta mal, no hay que pedirle a nadie que vuelva a vincular."""
    g, _ = _google(_respuesta(401, {"error": "invalid_client"}))

    with pytest.raises(CalendarError) as info:
        await g.crear_evento("RT", EXAMEN, zona_horaria="America/Lima")
    assert not isinstance(info.value, CalendarAuthError)


async def test_el_error_de_google_dice_el_motivo_para_el_log():
    """Sin el motivo, un client secret mal copiado no se distingue de otro fallo."""
    g, _ = _google(_respuesta(401, {"error": "invalid_client"}))

    with pytest.raises(CalendarError, match="invalid_client"):
        await g.canjear_codigo("CODIGO")


async def test_si_calendar_falla_es_un_error_que_se_puede_reintentar():
    """CU-09 FA-02."""
    g, _ = _google(_respuesta(200, {"access_token": "AT"}), _respuesta(503, {"error": {}}))

    with pytest.raises(CalendarError) as info:
        await g.crear_evento("RT", EXAMEN, zona_horaria="America/Lima")
    assert not isinstance(info.value, CalendarAuthError)


async def test_si_no_hay_red_es_un_error_que_se_puede_reintentar():
    g, http = _google()
    http.post = AsyncMock(side_effect=httpx.ConnectError("sin red"))

    with pytest.raises(CalendarError):
        await g.crear_evento("RT", EXAMEN, zona_horaria="America/Lima")


async def test_con_hora_de_fin_el_evento_dura_lo_que_dijo_la_persona():
    estudio = EventoCalendario(
        titulo="Estudiar", fecha=date(2026, 11, 14), hora=time(9, 0), hora_fin=time(12, 0)
    )
    g, http = _google(_respuesta(200, {"access_token": "AT"}), _respuesta(200, {"id": "e"}))

    await g.crear_evento("RT", estudio, zona_horaria="America/Lima")

    cuerpo = http.post.call_args_list[1].kwargs["json"]
    assert cuerpo["start"]["dateTime"] == "2026-11-14T09:00:00"
    assert cuerpo["end"]["dateTime"] == "2026-11-14T12:00:00"
