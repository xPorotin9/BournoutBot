"""Los prompts tienen que pedir lo que las historias de usuario prometen."""

import pytest

from app.emotional import prompts
from app.text import normalizar


def test_el_prompt_de_respuesta_empatica_pide_lo_que_dice_la_hu05():
    p = normalizar(prompts.respuesta_system("tristeza"))

    assert "tristeza" in p
    assert "80 palabras" in p
    assert "pregunta" in p
    assert "psicolog" in p


def test_el_prompt_del_clasificador_nombra_las_siete_emociones():
    from app.emotional.classifier import EMOCIONES

    p = normalizar(prompts.CLASIFICADOR_SYSTEM)
    for emocion in EMOCIONES:
        assert emocion in p


def test_la_respuesta_sabe_que_el_bot_puede_agendar_en_el_calendario():
    """Si alguien pide ayuda con su calendario, no se le dice que lo haga solo."""
    system = prompts.respuesta_system("neutro")

    assert "Google Calendar" in system
    assert "no tienes acceso" in system


# --- personalidad -------------------------------------------------------------


def test_el_bot_tiene_una_personalidad_con_humor():
    p = normalizar(prompts.respuesta_system("neutro"))

    assert "personalidad" in p
    assert "humor" in p


@pytest.mark.parametrize("emocion", ["tristeza", "ansiedad"])
def test_con_tristeza_o_ansiedad_no_hay_bromas(emocion):
    p = normalizar(prompts.respuesta_system(emocion))

    assert "ninguna broma" in p


@pytest.mark.parametrize("emocion", ["estres", "cansancio", "frustracion"])
def test_con_estres_primero_valida_y_despues_un_toque_de_humor(emocion):
    p = normalizar(prompts.respuesta_system(emocion))

    assert "primero valida" in p
    assert "un toque" in p


@pytest.mark.parametrize("emocion", ["positivo", "neutro"])
def test_con_buen_animo_el_humor_va_suelto(emocion):
    p = normalizar(prompts.respuesta_system(emocion))

    assert "humor con soltura" in p


def test_una_emocion_desconocida_va_por_lo_seguro():
    assert "ninguna broma" in normalizar(prompts.respuesta_system("otra"))
