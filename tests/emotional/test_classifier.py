"""Fase 5 - clasificador emocional (HU-04). Casos PU-09, PU-10, PU-11.

Nota de alcance: estas pruebas verifican que el modulo interprete bien lo que
el modelo devuelve, no que el modelo acierte. La precision real se mide con
conversaciones reales en el piloto interno del Sprint 5.
"""

import pytest

from app.emotional.classifier import EMOCIONES, NEUTRO, clasificar
from app.llm.fake import FakeLLM

# --- PU-09 -----------------------------------------------------------------


async def test_pu09_clasifica_el_mensaje_con_la_emocion_que_devuelve_el_modelo():
    llm = FakeLLM(['{"emocion": "estres", "confianza": 0.9}'])

    r = await clasificar("tengo tres examenes y no duermo", llm)

    assert r.emocion == "estres"
    assert r.confianza == 0.9


async def test_pu09_el_mensaje_del_usuario_va_como_turno_de_usuario():
    llm = FakeLLM(['{"emocion": "estres", "confianza": 0.9}'])

    await clasificar("tengo tres examenes y no duermo", llm)

    assert llm.calls[0].messages[-1] == {
        "role": "user",
        "content": "tengo tres examenes y no duermo",
    }
    assert llm.calls[0].json_mode is True


@pytest.mark.parametrize("emocion", sorted(EMOCIONES))
async def test_acepta_las_siete_emociones_del_proyecto(emocion):
    llm = FakeLLM(['{"emocion": "' + emocion + '", "confianza": 0.5}'])

    assert (await clasificar("algo", llm)).emocion == emocion


async def test_acepta_la_emocion_con_tildes_y_en_mayusculas():
    llm = FakeLLM(['{"emocion": "Frustración", "confianza": 0.7}'])

    assert (await clasificar("algo", llm)).emocion == "frustracion"


# --- PU-10 -----------------------------------------------------------------


@pytest.mark.parametrize(
    "respuesta",
    [
        "no soy json",
        "",
        "{roto",
        '{"emocion": "melancolia", "confianza": 0.8}',
        '{"confianza": 0.8}',
        '{"emocion": null}',
    ],
)
async def test_pu10_una_respuesta_invalida_cae_en_neutro_sin_lanzar_error(respuesta):
    llm = FakeLLM([respuesta])

    r = await clasificar("algo", llm)

    assert r.emocion == NEUTRO


async def test_una_confianza_absurda_no_rompe_nada():
    llm = FakeLLM(['{"emocion": "tristeza", "confianza": "muy alta"}'])

    r = await clasificar("algo", llm)

    assert r.emocion == "tristeza"
    assert 0.0 <= r.confianza <= 1.0


# --- PU-11 -----------------------------------------------------------------


async def test_pu11_un_timeout_dispara_un_reintento_y_el_segundo_intento_vale():
    llm = FakeLLM()
    llm.queue_timeout()
    llm.queue('{"emocion": "ansiedad", "confianza": 0.8}')

    r = await clasificar("algo", llm)

    assert r.emocion == "ansiedad"
    assert r.hubo_reintento is True
    assert len(llm.calls) == 2


async def test_pu11_si_falla_dos_veces_se_queda_en_neutro_y_no_reintenta_mas():
    llm = FakeLLM()
    llm.queue_timeout()
    llm.queue_timeout()

    r = await clasificar("algo", llm)

    assert r.emocion == NEUTRO
    assert r.hubo_reintento is True
    assert len(llm.calls) == 2


async def test_sin_fallos_no_hay_reintento():
    llm = FakeLLM(['{"emocion": "positivo", "confianza": 1.0}'])

    r = await clasificar("me fue bien", llm)

    assert r.hubo_reintento is False
    assert len(llm.calls) == 1


# --- fuera de alcance (HU-14) ------------------------------------------------


async def test_el_clasificador_tambien_dice_si_esta_fuera_de_alcance():
    llm = FakeLLM(['{"emocion": "neutro", "confianza": 0.7, "fuera_de_alcance": true}'])

    r = await clasificar("explícame las derivadas", llm)

    assert r.fuera_de_alcance is True


@pytest.mark.parametrize(
    "respuesta",
    [
        '{"emocion": "estres", "confianza": 0.9}',
        '{"emocion": "estres", "confianza": 0.9, "fuera_de_alcance": "si"}',
        '{"emocion": "estres", "confianza": 0.9, "fuera_de_alcance": false}',
        "esto no es json",
    ],
)
async def test_ante_la_duda_no_esta_fuera_de_alcance(respuesta):
    """Equivocarse hacia lo emocional es barato; hacia el otro lado, no."""
    llm = FakeLLM([respuesta])

    r = await clasificar("algo", llm)

    assert r.fuera_de_alcance is False


def test_el_prompt_del_clasificador_pide_el_campo_fuera_de_alcance():
    from app.emotional import prompts

    assert "fuera_de_alcance" in prompts.CLASIFICADOR_SYSTEM
