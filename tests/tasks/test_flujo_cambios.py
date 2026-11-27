"""Sprint 3 - modificar y cancelar un compromiso agendado, visto desde el router.

    HU-11  modificar un evento ("pásalo a las 5")
    HU-12  cancelar un evento ("ya no tengo la reunión")

Igual que al crear: nada cambia en el calendario sin un "si" explicito.
"""

from datetime import date, datetime, time

import pytest

from app import router
from app.calendar import seguridad
from app.calendar.fake import FakeCalendar
from app.config import Settings
from app.llm.fake import FakeLLM
from app.storage import repo
from app.storage.models import EstadoTarea, Task
from app.tasks import mensajes

WA_HASH = "hash-cambios"
AHORA = datetime(2026, 11, 27, 10, 0)  # viernes
SIN_CRISIS = '{"crisis": false}'


@pytest.fixture()
def config():
    return Settings(
        _env_file=None,
        token_secret="secreto-de-prueba",
        google_redirect_uri="https://bot.ejemplo/oauth/google/callback",
    )


@pytest.fixture()
def cal():
    return FakeCalendar()


@pytest.fixture()
def usuario(session, config):
    u = repo.get_or_create_user(session, WA_HASH)
    repo.registrar_consentimiento(session, u.id)
    repo.save_google_token(session, u.id, seguridad.cifrar("RT", config.token_secret))
    return u


@pytest.fixture()
def parcial(session, usuario):
    t = repo.save_propuesta(
        session,
        usuario.id,
        titulo="Parcial de cálculo",
        fecha=date(2026, 12, 4),
        hora=time(8, 0),
        hora_fin=time(10, 0),
    )
    repo.confirmar_tarea(session, t.id, google_event_id="ev-parcial")
    return t


async def _enviar(session, texto, llm, config, cal):
    return await router.procesar_mensaje(
        session, WA_HASH, texto, llm, config, calendar=cal, ahora=AHORA
    )


# --- HU-11: modificar --------------------------------------------------------


async def test_pedir_un_cambio_muestra_antes_y_despues_y_espera_el_si(
    session, parcial, config, cal
):
    llm = FakeLLM([SIN_CRISIS, f'{{"accion": "modificar", "id": {parcial.id}, "hora": "17:00"}}'])

    r = await _enviar(session, "pasa el parcial a las 5 de la tarde", llm, config, cal)

    assert r.es_tarea is True
    assert "08:00 a 10:00" in r.texto  # antes
    assert "17:00 a 19:00" in r.texto  # despues: conserva las 2 horas de duracion
    assert cal.actualizados == []  # nada cambia sin confirmacion


async def test_al_confirmar_se_actualiza_el_evento_y_la_tarea(session, parcial, config, cal):
    llm = FakeLLM(
        [SIN_CRISIS, f'{{"accion": "modificar", "id": {parcial.id}, "hora": "17:00"}}', SIN_CRISIS]
    )
    await _enviar(session, "pasa el parcial a las 5 de la tarde", llm, config, cal)

    r = await _enviar(session, "sí, cámbialo", llm, config, cal)

    assert r.texto == mensajes.MODIFICADA
    evento_id, evento = cal.actualizados[0]
    assert evento_id == "ev-parcial"
    assert (evento.hora, evento.hora_fin) == (time(17, 0), time(19, 0))
    assert evento.titulo == "Parcial de cálculo"
    tarea = session.get(Task, parcial.id)
    assert (tarea.hora, tarea.hora_fin) == (time(17, 0), time(19, 0))
    assert tarea.estado == EstadoTarea.CONFIRMADA


async def test_cambiar_solo_el_dia_conserva_la_hora(session, parcial, config, cal):
    llm = FakeLLM(
        [
            SIN_CRISIS,
            f'{{"accion": "modificar", "id": {parcial.id}, "fecha": "2026-12-07"}}',
            SIN_CRISIS,
        ]
    )
    await _enviar(session, "mueve el parcial al lunes", llm, config, cal)
    await _enviar(session, "sí", llm, config, cal)

    evento = cal.actualizados[0][1]
    assert evento.fecha == date(2026, 12, 7)
    assert (evento.hora, evento.hora_fin) == (time(8, 0), time(10, 0))


async def test_decir_no_deja_todo_como_estaba(session, parcial, config, cal):
    llm = FakeLLM(
        [SIN_CRISIS, f'{{"accion": "modificar", "id": {parcial.id}, "hora": "17:00"}}', SIN_CRISIS]
    )
    await _enviar(session, "pasa el parcial a las 5", llm, config, cal)

    r = await _enviar(session, "no, mejor no", llm, config, cal)

    assert r.texto == mensajes.CAMBIO_DESCARTADO
    assert cal.actualizados == []
    assert session.get(Task, parcial.id).hora == time(8, 0)


async def test_una_modificacion_sin_dato_pregunta_que_cambiar(session, parcial, config, cal):
    llm = FakeLLM([SIN_CRISIS, f'{{"accion": "modificar", "id": {parcial.id}}}'])

    r = await _enviar(session, "cambia el parcial", llm, config, cal)

    assert r.texto == mensajes.FALTA_CAMBIO


# --- HU-12: cancelar ---------------------------------------------------------


async def test_cancelar_pide_confirmacion_y_luego_borra_el_evento(session, parcial, config, cal):
    llm = FakeLLM([SIN_CRISIS, f'{{"accion": "cancelar", "id": {parcial.id}}}', SIN_CRISIS])

    r = await _enviar(session, "ya no tengo el parcial, bórralo", llm, config, cal)
    assert "Parcial de cálculo" in r.texto
    assert cal.borrados == []

    r = await _enviar(session, "sí", llm, config, cal)

    assert r.texto == mensajes.CANCELADA
    assert cal.borrados == ["ev-parcial"]
    assert session.get(Task, parcial.id).estado == EstadoTarea.CANCELADA


# --- casos borde -------------------------------------------------------------


async def test_si_no_encuentra_el_compromiso_muestra_la_agenda(session, parcial, config, cal):
    llm = FakeLLM([SIN_CRISIS, '{"accion": "cancelar", "id": 999}'])

    r = await _enviar(session, "cancela el examen de química", llm, config, cal)

    assert "No encontré" in r.texto
    assert "Parcial de cálculo" in r.texto


async def test_sin_nada_agendado_un_pedido_de_cambio_no_gasta_una_llamada(
    session, usuario, config, cal
):
    llm = FakeLLM([SIN_CRISIS, '{"emocion": "neutro", "confianza": 0.5}', "Cuéntame."])

    await _enviar(session, "cancela todo", llm, config, cal)

    # crisis + clasificador + respuesta: ninguna llamada para la agenda vacia
    assert len(llm.calls) == 3


async def test_si_google_falla_el_cambio_queda_pendiente_para_reintentar(
    session, parcial, config, cal
):
    llm = FakeLLM(
        [SIN_CRISIS, f'{{"accion": "cancelar", "id": {parcial.id}}}', SIN_CRISIS, SIN_CRISIS]
    )
    await _enviar(session, "cancela el parcial", llm, config, cal)
    cal.fallar_con_error()

    r = await _enviar(session, "sí", llm, config, cal)
    assert r.texto == mensajes.ERROR_CALENDARIO
    assert session.get(Task, parcial.id).estado == EstadoTarea.CONFIRMADA

    cal.recuperar()
    r = await _enviar(session, "sí", llm, config, cal)
    assert r.texto == mensajes.CANCELADA


async def test_si_el_permiso_se_perdio_pide_vincular_de_nuevo(session, parcial, config, cal):
    llm = FakeLLM([SIN_CRISIS, f'{{"accion": "cancelar", "id": {parcial.id}}}', SIN_CRISIS])
    await _enviar(session, "cancela el parcial", llm, config, cal)
    cal.fallar_con_permiso_revocado()

    r = await _enviar(session, "sí", llm, config, cal)

    assert "oauth/google/start" in r.texto
    assert repo.get_google_token(session, parcial.user_id) is None


async def test_un_mensaje_que_no_responde_al_cambio_lo_descarta_y_sigue(
    session, parcial, config, cal
):
    llm = FakeLLM(
        [
            SIN_CRISIS,
            f'{{"accion": "cancelar", "id": {parcial.id}}}',
            SIN_CRISIS,
            '{"emocion": "cansancio", "confianza": 0.9}',
            "Te leo.",
        ]
    )
    await _enviar(session, "cancela el parcial", llm, config, cal)

    r = await _enviar(session, "estoy agotado", llm, config, cal)

    assert r.emocion == "cansancio"
    assert repo.get_cambio_vigente(session, parcial.user_id, 30) is None
    assert cal.borrados == []


async def test_la_crisis_se_revisa_antes_que_un_cambio(session, parcial, config, cal):
    llm = FakeLLM()

    r = await _enviar(session, "cancela todo, me quiero matar", llm, config, cal)

    assert r.hubo_crisis is True
    assert cal.borrados == []
