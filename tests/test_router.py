"""Fase 7 - el router: quien decide que modulo atiende cada mensaje.

Orden que debe respetar siempre:

    onboarding -> crisis -> fuera de alcance -> clasificador -> respuesta

Crisis va antes que todo lo demas (salvo el consentimiento) porque es lo unico
que no puede fallar por llegar tarde.
"""

import pytest

from app import router
from app.config import Settings
from app.fallback import FUERA_DE_ALCANCE, SIN_TEXTO, parece_fuera_de_alcance
from app.llm.fake import FakeLLM
from app.storage import repo
from app.storage.models import EstadoOnboarding

WA_HASH = "hash-de-prueba"


@pytest.fixture()
def config():
    return Settings(
        _env_file=None,
        history_turns=5,
        contacto_psicologia_univ="Bienestar ULS, anexo 204",
    )


def _usuario_con_consentimiento(session):
    u = repo.get_or_create_user(session, WA_HASH)
    repo.registrar_consentimiento(session, u.id)
    return u


def _conversacion_normal(emocion="estres", respuesta="Te leo, suena pesado."):
    """Cola tipica: crisis dice que no, el clasificador clasifica, y se responde."""
    return FakeLLM(
        [
            '{"crisis": false}',
            '{"emocion": "' + emocion + '", "confianza": 0.8}',
            respuesta,
        ]
    )


# --- onboarding antes que nada ---------------------------------------------


async def test_un_usuario_nuevo_recibe_la_presentacion_y_no_llega_al_llm(session, config):
    llm = FakeLLM()

    r = await router.procesar_mensaje(session, WA_HASH, "hola", llm, config)

    assert "inteligencia artificial" in r.texto
    assert llm.calls == []


async def test_sin_consentimiento_no_se_guarda_ni_una_linea_del_historial(session, config):
    """El consentimiento es previo a guardar: antes de que acepte no se archiva nada."""
    llm = FakeLLM()

    await router.procesar_mensaje(session, WA_HASH, "hola", llm, config)
    await router.procesar_mensaje(session, WA_HASH, "ya", llm, config)
    await router.procesar_mensaje(session, WA_HASH, "no acepto", llm, config)

    u = repo.get_or_create_user(session, WA_HASH)
    assert u.estado_onboarding == EstadoOnboarding.RECHAZADO
    assert repo.get_recent_history(session, u.id, 50) == []


# --- crisis primero --------------------------------------------------------


async def test_una_crisis_corta_el_flujo_y_devuelve_la_derivacion(session, config):
    u = _usuario_con_consentimiento(session)
    llm = FakeLLM()

    r = await router.procesar_mensaje(session, WA_HASH, "ya no quiero vivir", llm, config)

    assert r.hubo_crisis is True
    assert "113" in r.texto
    assert "Bienestar ULS, anexo 204" in r.texto
    assert repo.get_crisis_events(session, u.id)[0].tipo_senal == "filtro_local"


async def test_en_una_crisis_no_se_clasifica_ni_se_responde_con_el_llm(session, config):
    _usuario_con_consentimiento(session)
    llm = FakeLLM()

    await router.procesar_mensaje(session, WA_HASH, "quiero matarme", llm, config)

    assert llm.calls == []


async def test_en_una_crisis_no_se_guarda_el_texto_del_mensaje(session, config):
    """RNF-0003: del episodio queda el registro, nunca lo que la persona escribio."""
    u = _usuario_con_consentimiento(session)
    llm = FakeLLM()

    await router.procesar_mensaje(session, WA_HASH, "quiero quitarme la vida", llm, config)

    textos = [m.texto for m in repo.get_recent_history(session, u.id, 50)]
    assert "quiero quitarme la vida" not in textos


# --- conversacion normal ---------------------------------------------------


async def test_una_conversacion_normal_clasifica_y_responde(session, config):
    u = _usuario_con_consentimiento(session)
    llm = _conversacion_normal()

    r = await router.procesar_mensaje(
        session, WA_HASH, "tengo tres examenes y no duermo", llm, config
    )

    assert r.hubo_crisis is False
    assert r.emocion == "estres"
    assert r.texto == "Te leo, suena pesado."

    historial = repo.get_recent_history(session, u.id, 50)
    assert [m.rol for m in historial] == ["user", "assistant"]
    assert historial[0].emocion == "estres"


async def test_el_detector_de_crisis_se_consulta_antes_que_el_clasificador(session, config):
    _usuario_con_consentimiento(session)
    llm = _conversacion_normal()

    await router.procesar_mensaje(session, WA_HASH, "estoy agotado", llm, config)

    assert "detector de senales de riesgo" in llm.calls[0].system
    assert "Clasificas el estado emocional" in llm.calls[1].system


async def test_el_responder_recibe_solo_los_ultimos_n_del_historial(session, config):
    u = _usuario_con_consentimiento(session)
    for i in range(10):
        repo.save_message(session, u.id, "user", "viejo " + str(i))
    llm = _conversacion_normal()

    await router.procesar_mensaje(session, WA_HASH, "estoy agotado", llm, config)

    assert len(llm.calls[2].messages) == config.history_turns


# --- fuera de alcance (HU-14, provisional) ---------------------------------


@pytest.mark.parametrize(
    "texto",
    [
        "resuelve este ejercicio de calculo",
        "hazme la tarea de fisica",
        "cuanto es 245 por 13",
        "quisiera resolver un ejercicio de derivadas",
        "ayudame a resolver esta integral",
        "necesito resolver unos problemas de fisica",
    ],
)
async def test_un_pedido_fuera_de_alcance_recibe_el_mensaje_de_repliegue(session, config, texto):
    _usuario_con_consentimiento(session)
    llm = FakeLLM(['{"crisis": false}'])

    r = await router.procesar_mensaje(session, WA_HASH, texto, llm, config)

    assert r.texto == FUERA_DE_ALCANCE
    assert r.fuera_de_alcance is True


async def test_un_mensaje_emocional_no_se_confunde_con_uno_fuera_de_alcance(session, config):
    _usuario_con_consentimiento(session)
    llm = _conversacion_normal(emocion="cansancio", respuesta="Suena a que estas al limite.")

    r = await router.procesar_mensaje(
        session, WA_HASH, "ya no puedo resolver nada, estoy agotado", llm, config
    )

    assert r.fuera_de_alcance is False
    assert r.texto == "Suena a que estas al limite."


@pytest.mark.parametrize(
    "texto",
    [
        "no se como resolver mis problemas",
        "quiero resolver lo que siento",
        "no puedo resolver nada",
    ],
)
def test_resolver_sin_objeto_academico_no_es_fuera_de_alcance(texto):
    assert parece_fuera_de_alcance(texto) is False


def test_el_mensaje_fuera_de_alcance_orienta_a_otros_recursos():
    assert "Khan Academy" in FUERA_DE_ALCANCE
    assert "docente" in FUERA_DE_ALCANCE


# --- casos de borde --------------------------------------------------------


async def test_un_mensaje_vacio_no_llega_al_llm(session, config):
    _usuario_con_consentimiento(session)
    llm = FakeLLM()

    r = await router.procesar_mensaje(session, WA_HASH, "   ", llm, config)

    assert r.texto == SIN_TEXTO
    assert llm.calls == []


async def test_dos_mensajes_seguidos_comparten_el_mismo_usuario(session, config):
    _usuario_con_consentimiento(session)

    await router.procesar_mensaje(session, WA_HASH, "hola", _conversacion_normal(), config)
    await router.procesar_mensaje(session, WA_HASH, "sigo aqui", _conversacion_normal(), config)

    u = repo.get_or_create_user(session, WA_HASH)
    assert len(repo.get_recent_history(session, u.id, 50)) == 4


# --- fuera de alcance con el LLM (HU-14) ---------------------------------------


@pytest.mark.parametrize(
    "texto",
    [
        "me podrías explicar cómo se saca una derivada",
        "cuál es la capital de Australia",
        "pásame una receta de pizza casera",
    ],
)
async def test_lo_que_la_lista_no_atrapa_lo_detecta_el_clasificador(session, config, texto):
    """La lista de frases es el filtro rapido; el LLM cubre todo lo demas, en la
    misma llamada que ya clasifica la emocion (sin costo extra)."""
    _usuario_con_consentimiento(session)
    llm = FakeLLM(
        ['{"crisis": false}', '{"emocion": "neutro", "confianza": 0.8, "fuera_de_alcance": true}']
    )

    r = await router.procesar_mensaje(session, WA_HASH, texto, llm, config)

    assert r.texto == FUERA_DE_ALCANCE
    assert r.fuera_de_alcance is True
    assert len(llm.calls) == 2  # crisis + clasificador; no se genera respuesta empatica


async def test_un_pedido_fuera_de_alcance_no_se_guarda_en_el_historial(session, config):
    u = _usuario_con_consentimiento(session)
    llm = FakeLLM(
        ['{"crisis": false}', '{"emocion": "neutro", "confianza": 0.8, "fuera_de_alcance": true}']
    )

    await router.procesar_mensaje(session, WA_HASH, "explícame las derivadas", llm, config)

    assert repo.get_recent_history(session, u.id, 10) == []


async def test_un_desahogo_sobre_un_curso_sigue_siendo_emocional(session, config):
    """Si el modelo dice que no esta fuera de alcance, se responde con empatia."""
    _usuario_con_consentimiento(session)
    llm = FakeLLM(
        [
            '{"crisis": false}',
            '{"emocion": "frustracion", "confianza": 0.9, "fuera_de_alcance": false}',
            "Que frustrante cuando no sale.",
        ]
    )

    r = await router.procesar_mensaje(
        session, WA_HASH, "no me sale el ejercicio de cálculo y ya me harté", llm, config
    )

    assert r.fuera_de_alcance is False
    assert r.emocion == "frustracion"
    assert r.texto == "Que frustrante cuando no sale."
