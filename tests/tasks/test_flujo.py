"""Sprint 3 - flujo completo de una tarea, visto desde el router.

    HU-08  extraer la tarea
    HU-09  confirmar antes de registrar
    HU-10  crear el evento en Google Calendar

Orden que se cuida: crisis sigue yendo antes que las tareas.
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

WA_HASH = "hash-de-prueba"
AHORA = datetime(2026, 11, 13, 16, 0)  # viernes

SIN_CRISIS = '{"crisis": false}'
EXAMEN = (
    '{"es_tarea": true, "titulo": "Examen de cálculo", "fecha": "2026-11-20", '
    '"hora": "10:00", "descripcion": null}'
)
MENSAJE = "el viernes a las 10 tengo examen de cálculo"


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
def usuario(session):
    u = repo.get_or_create_user(session, WA_HASH)
    repo.registrar_consentimiento(session, u.id)
    return u


@pytest.fixture()
def vinculado(session, usuario, config):
    repo.save_google_token(session, usuario.id, seguridad.cifrar("RT", config.token_secret))
    return usuario


async def _enviar(session, texto, llm, config, cal):
    return await router.procesar_mensaje(
        session, WA_HASH, texto, llm, config, calendar=cal, ahora=AHORA
    )


def _tareas(session):
    return list(session.query(Task).order_by(Task.id))


# --- HU-08 / HU-09: propuesta ----------------------------------------------


async def test_una_tarea_se_resume_y_se_pide_confirmacion(session, vinculado, config, cal):
    llm = FakeLLM([SIN_CRISIS, EXAMEN])

    r = await _enviar(session, MENSAJE, llm, config, cal)

    assert r.es_tarea is True
    assert "Examen de cálculo" in r.texto
    assert "vie. 20 nov" in r.texto
    assert "10:00 a 11:00" in r.texto
    assert cal.eventos == []  # nada se registra sin confirmacion
    assert _tareas(session)[0].estado == EstadoTarea.PROPUESTA


async def test_la_crisis_se_revisa_antes_que_la_tarea(session, vinculado, config, cal):
    llm = FakeLLM()

    r = await _enviar(session, "el viernes me quiero matar", llm, config, cal)

    assert r.hubo_crisis is True
    assert _tareas(session) == []


async def test_sin_fecha_valida_se_pide_aclaracion_y_no_se_propone_nada(
    session, vinculado, config, cal
):
    llm = FakeLLM([SIN_CRISIS, '{"es_tarea": true, "titulo": "Examen", "fecha": null}'])

    r = await _enviar(session, "agéndame el examen de cálculo", llm, config, cal)

    assert r.texto == mensajes.FALTA_FECHA
    assert _tareas(session) == []


async def test_si_no_era_una_tarea_el_mensaje_sigue_al_modulo_emocional(
    session, vinculado, config, cal
):
    llm = FakeLLM(
        [
            SIN_CRISIS,
            '{"es_tarea": false}',
            '{"emocion": "estres", "confianza": 0.9}',
            "Suena a una semana pesada.",
        ]
    )

    r = await _enviar(session, "esta semana ha sido horrible", llm, config, cal)

    assert r.es_tarea is False
    assert r.emocion == "estres"
    assert r.texto == "Suena a una semana pesada."


async def test_un_mensaje_sin_pistas_de_fecha_no_consulta_al_extractor(
    session, vinculado, config, cal
):
    llm = FakeLLM([SIN_CRISIS, '{"emocion": "cansancio", "confianza": 0.9}', "Te leo."])

    await _enviar(session, "estoy agotado", llm, config, cal)

    assert len(llm.calls) == 3


async def test_sin_calendario_configurado_el_modulo_de_tareas_no_participa(
    session, usuario, config
):
    llm = FakeLLM([SIN_CRISIS, '{"emocion": "neutro", "confianza": 0.5}', "Cuéntame más."])

    r = await router.procesar_mensaje(session, WA_HASH, MENSAJE, llm, config)

    assert r.es_tarea is False


# --- HU-10: confirmacion y registro ----------------------------------------


async def test_al_confirmar_se_crea_el_evento_en_el_calendario(session, vinculado, config, cal):
    llm = FakeLLM([SIN_CRISIS, EXAMEN, SIN_CRISIS])
    await _enviar(session, MENSAJE, llm, config, cal)

    r = await _enviar(session, "sí", llm, config, cal)

    assert r.texto == mensajes.REGISTRADA
    refresh, evento, zona = cal.eventos[0]
    assert refresh == "RT"  # se descifro antes de usarlo
    assert evento.titulo == "Examen de cálculo"
    assert evento.fecha == date(2026, 11, 20)
    assert evento.hora == time(10, 0)
    assert zona == "America/Lima"
    tarea = _tareas(session)[0]
    assert tarea.estado == EstadoTarea.CONFIRMADA
    assert tarea.google_event_id == "evento-1"


async def test_al_decir_que_no_se_descarta_y_no_se_crea_nada(session, vinculado, config, cal):
    llm = FakeLLM([SIN_CRISIS, EXAMEN, SIN_CRISIS])
    await _enviar(session, MENSAJE, llm, config, cal)

    r = await _enviar(session, "no", llm, config, cal)

    assert r.texto == mensajes.DESCARTADA
    assert cal.eventos == []
    assert _tareas(session)[0].estado == EstadoTarea.DESCARTADA


async def test_un_si_suelto_sin_propuesta_pendiente_no_agenda_nada(session, vinculado, config, cal):
    llm = FakeLLM([SIN_CRISIS, '{"emocion": "neutro", "confianza": 0.5}', "Dime."])

    r = await _enviar(session, "sí", llm, config, cal)

    assert r.es_tarea is False
    assert cal.eventos == []


async def test_una_correccion_actualiza_la_propuesta_y_vuelve_a_preguntar(
    session, vinculado, config, cal
):
    """HU-09: si indico que esta mal, puedo corregir antes de guardar."""
    corregida = EXAMEN.replace("10:00", "11:00")
    llm = FakeLLM([SIN_CRISIS, EXAMEN, SIN_CRISIS, corregida, SIN_CRISIS])
    await _enviar(session, MENSAJE, llm, config, cal)

    r = await _enviar(session, "no, es a las 11", llm, config, cal)

    assert "11:00 a 12:00" in r.texto
    assert cal.eventos == []

    await _enviar(session, "sí", llm, config, cal)
    assert cal.eventos[0][1].hora == time(11, 0)
    assert len([t for t in _tareas(session) if t.estado == EstadoTarea.CONFIRMADA]) == 1


async def test_con_una_propuesta_pendiente_un_desahogo_va_al_modulo_emocional(
    session, vinculado, config, cal
):
    llm = FakeLLM(
        [
            SIN_CRISIS,
            EXAMEN,
            SIN_CRISIS,
            '{"es_tarea": false}',
            '{"emocion": "ansiedad", "confianza": 0.9}',
            "Es normal ponerse así antes de un examen.",
        ]
    )
    await _enviar(session, MENSAJE, llm, config, cal)

    r = await _enviar(session, "me da pánico ese examen", llm, config, cal)

    assert r.emocion == "ansiedad"
    assert cal.eventos == []


async def test_con_una_propuesta_pendiente_la_crisis_sigue_yendo_primero(
    session, vinculado, config, cal
):
    llm = FakeLLM([SIN_CRISIS, EXAMEN])
    await _enviar(session, MENSAJE, llm, config, cal)

    r = await _enviar(session, "sí, y ya no quiero vivir", llm, config, cal)

    assert r.hubo_crisis is True
    assert cal.eventos == []


# --- vinculacion ------------------------------------------------------------


async def test_sin_calendario_vinculado_se_manda_el_enlace_y_se_guarda_la_propuesta(
    session, usuario, config, cal
):
    llm = FakeLLM([SIN_CRISIS, EXAMEN])

    r = await _enviar(session, MENSAJE, llm, config, cal)

    assert "https://bot.ejemplo/oauth/google/start?state=" in r.texto
    assert "Examen de cálculo" in r.texto
    assert cal.eventos == []
    assert _tareas(session)[0].estado == EstadoTarea.PROPUESTA


async def test_el_enlace_identifica_al_usuario_con_un_state_firmado(session, usuario, config, cal):
    llm = FakeLLM([SIN_CRISIS, EXAMEN])

    r = await _enviar(session, MENSAJE, llm, config, cal)

    state = r.texto.split("state=")[1].split()[0]
    assert seguridad.leer_state(state, config.token_secret) == usuario.id


async def test_confirmar_sin_haber_vinculado_vuelve_a_mandar_el_enlace(
    session, usuario, config, cal
):
    llm = FakeLLM([SIN_CRISIS, EXAMEN, SIN_CRISIS])
    await _enviar(session, MENSAJE, llm, config, cal)

    r = await _enviar(session, "sí", llm, config, cal)

    assert "/oauth/google/start?state=" in r.texto
    assert cal.eventos == []
    assert _tareas(session)[0].estado == EstadoTarea.PROPUESTA


async def test_despues_de_vincular_el_si_registra_la_tarea_que_estaba_esperando(
    session, usuario, config, cal
):
    llm = FakeLLM([SIN_CRISIS, EXAMEN, SIN_CRISIS])
    await _enviar(session, MENSAJE, llm, config, cal)
    repo.save_google_token(session, usuario.id, seguridad.cifrar("RT", config.token_secret))

    r = await _enviar(session, "sí", llm, config, cal)

    assert r.texto == mensajes.REGISTRADA
    assert len(cal.eventos) == 1


# --- fallos de Google (CU-09) ----------------------------------------------


async def test_si_el_permiso_fue_revocado_se_pide_vincular_de_nuevo(
    session, vinculado, config, cal
):
    """FA-01."""
    llm = FakeLLM([SIN_CRISIS, EXAMEN, SIN_CRISIS])
    await _enviar(session, MENSAJE, llm, config, cal)
    cal.fallar_con_permiso_revocado()

    r = await _enviar(session, "sí", llm, config, cal)

    assert "/oauth/google/start?state=" in r.texto
    assert repo.get_google_token(session, vinculado.id) is None
    assert _tareas(session)[0].estado == EstadoTarea.PROPUESTA


async def test_si_google_falla_la_tarea_queda_pendiente_para_reintentar(
    session, vinculado, config, cal
):
    """FA-02."""
    llm = FakeLLM([SIN_CRISIS, EXAMEN, SIN_CRISIS, SIN_CRISIS])
    await _enviar(session, MENSAJE, llm, config, cal)
    cal.fallar_con_error()

    r = await _enviar(session, "sí", llm, config, cal)

    assert r.texto == mensajes.ERROR_CALENDARIO
    assert _tareas(session)[0].estado == EstadoTarea.PROPUESTA

    cal.recuperar()
    r = await _enviar(session, "sí", llm, config, cal)
    assert r.texto == mensajes.REGISTRADA


async def test_un_token_que_no_se_puede_descifrar_obliga_a_vincular_de_nuevo(
    session, usuario, config, cal
):
    repo.save_google_token(session, usuario.id, seguridad.cifrar("RT", "otro-secreto"))
    llm = FakeLLM([SIN_CRISIS, EXAMEN, SIN_CRISIS])
    await _enviar(session, MENSAJE, llm, config, cal)

    r = await _enviar(session, "sí", llm, config, cal)

    assert "/oauth/google/start?state=" in r.texto


# --- privacidad -------------------------------------------------------------


async def test_los_mensajes_de_tareas_no_entran_al_historial_emocional(
    session, vinculado, config, cal
):
    llm = FakeLLM([SIN_CRISIS, EXAMEN, SIN_CRISIS])
    await _enviar(session, MENSAJE, llm, config, cal)
    await _enviar(session, "sí", llm, config, cal)

    assert repo.get_recent_history(session, vinculado.id, 50) == []


# --- hora de fin -------------------------------------------------------------

ESTUDIO = (
    '{"es_tarea": true, "titulo": "Estudiar", "fecha": "2026-11-14", '
    '"hora": "09:00", "hora_fin": "12:00", "descripcion": null}'
)


async def test_de_9_hasta_mediodia_se_propone_y_agenda_de_9_a_12(session, vinculado, config, cal):
    llm = FakeLLM([SIN_CRISIS, ESTUDIO, SIN_CRISIS])

    r = await _enviar(session, "mañana estudio de 9 hasta mediodía", llm, config, cal)
    assert "09:00 a 12:00" in r.texto

    await _enviar(session, "sí", llm, config, cal)
    evento = cal.eventos[0][1]
    assert evento.hora == time(9, 0)
    assert evento.hora_fin == time(12, 0)


async def test_una_correccion_conserva_la_hora_de_fin(session, vinculado, config, cal):
    corregida = ESTUDIO.replace("Estudiar", "Estudiar cálculo")
    llm = FakeLLM([SIN_CRISIS, ESTUDIO, SIN_CRISIS, corregida, SIN_CRISIS])
    await _enviar(session, "mañana estudio de 9 hasta mediodía", llm, config, cal)

    await _enviar(session, "es de cálculo", llm, config, cal)
    assert "hasta las 12:00" in llm.calls[3].system

    await _enviar(session, "sí", llm, config, cal)
    assert cal.eventos[0][1].hora_fin == time(12, 0)


# --- confirmaciones con frases naturales --------------------------------------


@pytest.mark.parametrize(
    "respuesta",
    ["Si, así está bien", "Guardalo tu", "agéndalo porfa", "ok dale", "perfecto", "sí, confirmo"],
)
async def test_una_confirmacion_con_frase_natural_registra_la_tarea(
    session, vinculado, config, cal, respuesta
):
    llm = FakeLLM([SIN_CRISIS, EXAMEN, SIN_CRISIS])
    await _enviar(session, MENSAJE, llm, config, cal)

    r = await _enviar(session, respuesta, llm, config, cal)

    assert r.texto == mensajes.REGISTRADA
    assert len(cal.eventos) == 1


@pytest.mark.parametrize("respuesta", ["no, mejor no", "no lo guardes"])
async def test_un_rechazo_con_frase_natural_descarta_la_tarea(
    session, vinculado, config, cal, respuesta
):
    llm = FakeLLM([SIN_CRISIS, EXAMEN, SIN_CRISIS])
    await _enviar(session, MENSAJE, llm, config, cal)

    r = await _enviar(session, respuesta, llm, config, cal)

    assert r.texto == mensajes.DESCARTADA
    assert cal.eventos == []


async def test_un_si_con_un_cambio_de_hora_es_una_correccion_no_una_confirmacion(
    session, vinculado, config, cal
):
    corregida = EXAMEN.replace("10:00", "17:00")
    llm = FakeLLM([SIN_CRISIS, EXAMEN, SIN_CRISIS, corregida])
    await _enviar(session, MENSAJE, llm, config, cal)

    r = await _enviar(session, "sí, pero a las 5 de la tarde", llm, config, cal)

    assert cal.eventos == []
    assert "17:00" in r.texto
