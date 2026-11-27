"""Los prompts tienen que pedir lo que las historias de usuario prometen."""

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
