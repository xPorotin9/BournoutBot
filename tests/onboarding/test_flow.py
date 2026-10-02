"""Fase 3 - maquina de estados del onboarding. Casos PU-01 a PU-05."""

import pytest

from app.onboarding import messages
from app.onboarding.flow import procesar
from app.storage import repo
from app.storage.models import EstadoOnboarding


@pytest.fixture()
def usuario(session):
    return repo.get_or_create_user(session, "hash-de-prueba")


def _llevar_a(session, usuario, estado: EstadoOnboarding):
    repo.set_estado_onboarding(session, usuario.id, estado)
    return usuario


# --- PU-01 -----------------------------------------------------------------


def test_pu01_el_primer_mensaje_recibe_la_presentacion(session, usuario):
    r = procesar(session, usuario, "hola")

    assert r.reply == messages.PRESENTACION
    assert r.continuar is False
    assert usuario.estado_onboarding == EstadoOnboarding.PRESENTADO


# --- PU-02 -----------------------------------------------------------------


def test_pu02_tras_la_presentacion_llega_el_aviso_de_privacidad(session, usuario):
    _llevar_a(session, usuario, EstadoOnboarding.PRESENTADO)

    r = procesar(session, usuario, "ok")

    assert r.reply == messages.PRIVACIDAD
    assert r.continuar is False
    assert usuario.estado_onboarding == EstadoOnboarding.PRIVACIDAD_MOSTRADA


def test_pu02_la_privacidad_va_antes_del_consentimiento_nunca_al_reves(session, usuario):
    primero = procesar(session, usuario, "hola")
    segundo = procesar(session, usuario, "ya")

    assert primero.reply == messages.PRESENTACION
    assert segundo.reply == messages.PRIVACIDAD
    assert usuario.consentimiento_at is None


# --- PU-03 -----------------------------------------------------------------


@pytest.mark.parametrize(
    "respuesta", ["acepto", "Acepto", "ACEPTO", "sí", "si", "Sí", "ok", "de acuerdo", "  acepto.  "]
)
def test_pu03_acepta_sin_importar_mayusculas_ni_tildes(session, usuario, respuesta):
    _llevar_a(session, usuario, EstadoOnboarding.PRIVACIDAD_MOSTRADA)

    r = procesar(session, usuario, respuesta)

    assert usuario.estado_onboarding == EstadoOnboarding.ACEPTADO
    assert usuario.consentimiento_at is not None
    assert r.reply == messages.BIENVENIDA
    assert r.continuar is False


# --- PU-04 -----------------------------------------------------------------


@pytest.mark.parametrize("respuesta", ["no", "no acepto", "No acepto", "no gracias", "prefiero no"])
def test_pu04_si_no_acepta_se_despide_y_queda_bloqueado(session, usuario, respuesta):
    _llevar_a(session, usuario, EstadoOnboarding.PRIVACIDAD_MOSTRADA)

    r = procesar(session, usuario, respuesta)

    assert usuario.estado_onboarding == EstadoOnboarding.RECHAZADO
    assert usuario.consentimiento_at is None
    assert r.reply == messages.DESPEDIDA
    assert r.continuar is False


# --- PU-05 -----------------------------------------------------------------


@pytest.mark.parametrize(
    "estado",
    [
        EstadoOnboarding.NUEVO,
        EstadoOnboarding.PRESENTADO,
        EstadoOnboarding.PRIVACIDAD_MOSTRADA,
        EstadoOnboarding.RECHAZADO,
    ],
)
def test_pu05_sin_consentimiento_el_mensaje_no_pasa_al_modulo_emocional(session, usuario, estado):
    _llevar_a(session, usuario, estado)

    r = procesar(session, usuario, "me siento fatal con los examenes")

    assert r.continuar is False


def test_con_consentimiento_el_mensaje_si_pasa_al_modulo_emocional(session, usuario):
    _llevar_a(session, usuario, EstadoOnboarding.ACEPTADO)

    r = procesar(session, usuario, "me siento fatal con los examenes")

    assert r.continuar is True
    assert r.reply is None


# --- casos de borde --------------------------------------------------------


def test_una_respuesta_ambigua_vuelve_a_preguntar_sin_dar_por_aceptado(session, usuario):
    """Ante la duda no se registra consentimiento: se pregunta de nuevo."""
    _llevar_a(session, usuario, EstadoOnboarding.PRIVACIDAD_MOSTRADA)

    r = procesar(session, usuario, "mmm no se, que guardas exactamente?")

    assert usuario.estado_onboarding == EstadoOnboarding.PRIVACIDAD_MOSTRADA
    assert usuario.consentimiento_at is None
    assert r.reply == messages.PEDIR_CONFIRMACION


def test_quien_rechazo_recibe_el_mensaje_de_bloqueo_y_no_la_despedida_otra_vez(session, usuario):
    _llevar_a(session, usuario, EstadoOnboarding.RECHAZADO)

    r = procesar(session, usuario, "hola")

    assert r.reply == messages.BLOQUEADO


def test_quien_rechazo_puede_aceptar_despues(session, usuario):
    _llevar_a(session, usuario, EstadoOnboarding.RECHAZADO)

    r = procesar(session, usuario, "acepto")

    assert usuario.estado_onboarding == EstadoOnboarding.ACEPTADO
    assert usuario.consentimiento_at is not None
    assert r.reply == messages.BIENVENIDA
