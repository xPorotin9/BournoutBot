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


# --- variedad: que no empiece siempre igual --------------------------------------


def test_prohibe_las_muletillas_de_entrada():
    p = normalizar(prompts.respuesta_system("estres"))

    for muletilla in ("te entiendo", "entiendo", "te noto", "es normal que"):
        assert muletilla in p  # aparecen en la lista de lo que NO debe decir
    assert "no empieces" in p


def test_pide_no_repetir_como_empezo_antes():
    assert "mensajes anteriores" in normalizar(prompts.respuesta_system("neutro"))


def test_cada_respuesta_recibe_una_forma_de_empezar_al_azar():
    import random

    inicios = {prompts.inicio_sugerido("neutro", random.Random(semilla)) for semilla in range(60)}

    assert len(inicios) >= 8
    assert prompts.inicio_sugerido("neutro", random.Random(1)) in prompts.respuesta_system(
        "neutro", random.Random(1)
    )


@pytest.mark.parametrize("emocion", ["tristeza", "ansiedad", "otra"])
def test_con_tristeza_solo_hay_inicios_calidos(emocion):
    import random

    for semilla in range(60):
        inicio = prompts.inicio_sugerido(emocion, random.Random(semilla))
        assert inicio in prompts.INICIOS_CALIDOS


def test_hay_muchas_formas_de_empezar():
    assert len(prompts.INICIOS_CALIDOS) >= 8
    assert len(prompts.INICIOS_CON_CHISPA) >= 8


def test_aclara_que_es_espanol_peruano_y_no_voseo():
    p = normalizar(prompts.respuesta_system("neutro"))

    assert "tu tienes" in p and "vos" in p
