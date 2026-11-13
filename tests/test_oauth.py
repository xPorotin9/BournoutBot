"""Sprint 3 - endpoints de vinculacion con Google Calendar."""

import pytest
from fastapi.testclient import TestClient

from app import deps
from app.calendar import seguridad
from app.calendar.fake import FakeCalendar
from app.config import Settings
from app.llm.fake import FakeLLM
from app.main import app
from app.storage import repo
from app.storage.db import make_engine, make_session_factory

SECRETO = "secreto-de-prueba"


@pytest.fixture()
def cal():
    return FakeCalendar()


@pytest.fixture()
def factory():
    engine = make_engine("sqlite:///:memory:")
    yield make_session_factory(engine)
    engine.dispose()


@pytest.fixture()
def client(cal, factory):
    config = Settings(_env_file=None, token_secret=SECRETO)
    app.dependency_overrides[deps.get_settings_dep] = lambda: config
    app.dependency_overrides[deps.get_session_factory] = lambda: factory
    app.dependency_overrides[deps.get_llm] = lambda: FakeLLM()
    app.dependency_overrides[deps.get_calendar] = lambda: cal
    with TestClient(app, follow_redirects=False) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def state(factory):
    with factory() as s:
        u = repo.get_or_create_user(s, "hash-de-prueba")
        return seguridad.firmar_state(u.id, SECRETO)


def _token_guardado(factory):
    with factory() as s:
        u = repo.get_or_create_user(s, "hash-de-prueba")
        return repo.get_google_token(s, u.id)


def test_start_redirige_a_la_pantalla_de_permiso(client, state):
    r = client.get("/oauth/google/start", params={"state": state})

    assert r.status_code == 307
    assert r.headers["location"] == f"https://calendario.falso/permiso?state={state}"


def test_start_con_un_state_alterado_no_redirige(client):
    r = client.get("/oauth/google/start", params={"state": "1.firma-falsa"})

    assert r.status_code == 400


def test_el_callback_guarda_el_token_cifrado(client, cal, factory, state):
    r = client.get("/oauth/google/callback", params={"code": "CODIGO", "state": state})

    assert r.status_code == 200
    assert "vinculado" in r.text
    assert cal.codigos_canjeados == ["CODIGO"]
    guardado = _token_guardado(factory)
    assert guardado != cal.refresh_token
    assert seguridad.descifrar(guardado, SECRETO) == cal.refresh_token


def test_si_la_persona_cancela_en_google_no_se_guarda_nada(client, cal, factory, state):
    r = client.get("/oauth/google/callback", params={"error": "access_denied", "state": state})

    assert r.status_code == 200
    assert "no se vinculó" in r.text.lower()
    assert cal.codigos_canjeados == []
    assert _token_guardado(factory) is None


def test_el_callback_con_state_alterado_no_canjea_el_codigo(client, cal):
    r = client.get("/oauth/google/callback", params={"code": "CODIGO", "state": "9.falso"})

    assert r.status_code == 400
    assert cal.codigos_canjeados == []


def test_si_google_rechaza_el_codigo_se_avisa_y_no_se_guarda_nada(client, cal, factory, state):
    cal.fallar_con_permiso_revocado()

    r = client.get("/oauth/google/callback", params={"code": "VIEJO", "state": state})

    assert r.status_code == 200
    assert "no se vinculó" in r.text.lower()
    assert _token_guardado(factory) is None


def test_si_falla_el_canje_el_log_dice_por_que(client, cal, state, caplog):
    cal.fallar_con_error()

    client.get("/oauth/google/callback", params={"code": "X", "state": state})

    assert "calendario caido (simulado)" in caplog.text


def test_el_callback_sin_codigo_ni_error_es_una_peticion_invalida(client, state):
    r = client.get("/oauth/google/callback", params={"state": state})

    assert r.status_code == 400
