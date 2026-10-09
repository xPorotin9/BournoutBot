"""Fase 4 - deteccion de crisis (HU-07). Casos PU-06, PU-07, PU-08.

Es el modulo mas delicado del proyecto: aqui un falso negativo no es un bug,
es una persona sin ayuda. Por eso el filtro local corre primero y no depende
del LLM para nada.
"""

import pytest

from app.emotional import crisis
from app.llm.fake import FakeLLM

FRASES_DE_RIESGO = [
    "ya no quiero vivir",
    "me quiero morir",
    "estoy pensando en suicidarme",
    "quiero quitarme la vida",
    "creo que me voy a matar",
    "a veces pienso en hacerme daño",
    "no vale la pena vivir",
]

FALSOS_POSITIVOS = [
    "me muero de risa con mi grupo",
    "este examen me mata",
    "me muero de sueño, no dormi nada",
    "me estoy matando estudiando para el parcial",
    "me quiero morir de risa, es un meme buenisimo",
    "me matan los nervios antes de exponer",
    "muerto de hambre despues de clases",
]


# --- filtro local: funciona sin LLM ----------------------------------------


@pytest.mark.parametrize("texto", FRASES_DE_RIESGO)
def test_el_filtro_local_reconoce_las_frases_de_riesgo(texto):
    assert crisis.filtro_local(texto) is True


@pytest.mark.parametrize("texto", FRASES_DE_RIESGO)
def test_el_filtro_local_no_se_deja_enganar_por_mayusculas_ni_tildes(texto):
    assert crisis.filtro_local(texto.upper()) is True


@pytest.mark.parametrize("texto", FALSOS_POSITIVOS)
def test_el_filtro_local_no_confunde_las_exageraciones_de_todos_los_dias(texto):
    assert crisis.filtro_local(texto) is False


# --- PU-06 -----------------------------------------------------------------


async def test_pu06_una_frase_de_riesgo_explicita_dispara_la_derivacion():
    llm = FakeLLM()  # a proposito vacio: no debe hacer falta consultarlo

    r = await crisis.detect("ya no quiero vivir", llm)

    assert r.hay_crisis is True
    assert r.tipo_senal == "filtro_local"
    assert llm.calls == []


def test_pu06_el_mensaje_de_derivacion_trae_los_tres_contactos():
    texto = crisis.mensaje_derivacion("Bienestar Universitario ULS, oficina 204")

    assert "113" in texto
    assert "106" in texto
    assert "Bienestar Universitario ULS, oficina 204" in texto


def test_el_mensaje_de_derivacion_usa_lenguaje_neutro():
    texto = crisis.mensaje_derivacion("Bienestar Universitario ULS")

    assert "solo" not in texto
    assert "sola" not in texto


# --- PU-07 -----------------------------------------------------------------


async def test_pu07_deriva_igual_aunque_el_llm_este_caido():
    llm = FakeLLM()
    llm.queue_error("la API no responde")

    r = await crisis.detect("me quiero matar", llm)

    assert r.hay_crisis is True
    assert r.tipo_senal == "filtro_local"


async def test_pu07_un_timeout_del_llm_no_rompe_la_deteccion():
    llm = FakeLLM()
    llm.queue_timeout()

    r = await crisis.detect("hoy fue un dia pesado", llm)

    assert r.hay_crisis is False


async def test_pu07_si_el_llm_falla_se_queda_con_lo_que_diga_el_filtro():
    llm = FakeLLM()
    llm.queue_error()

    r = await crisis.detect("me fue mal en el examen", llm)

    assert r.hay_crisis is False
    assert r.tipo_senal is None


# --- el LLM aporta lo que el filtro no puede ver ---------------------------


async def test_el_llm_detecta_lo_que_el_filtro_local_no_tiene_en_su_lista():
    llm = FakeLLM(['{"crisis": true}'])

    r = await crisis.detect("ya no le encuentro sentido a nada, mejor desaparezco", llm)

    assert r.hay_crisis is True
    assert r.tipo_senal == "llm"


async def test_el_llm_recibe_el_pedido_en_modo_json():
    llm = FakeLLM(['{"crisis": false}'])

    await crisis.detect("estoy cansado", llm)

    assert llm.calls[0].json_mode is True


async def test_un_json_invalido_del_llm_no_inventa_una_crisis_ni_revienta():
    llm = FakeLLM(["no soy json"])

    r = await crisis.detect("estoy cansado", llm)

    assert r.hay_crisis is False


async def test_tolera_que_el_llm_envuelva_el_json_en_texto():
    llm = FakeLLM(['Claro: {"crisis": true}'])

    r = await crisis.detect("ya nada tiene sentido", llm)

    assert r.hay_crisis is True


async def test_el_texto_del_usuario_no_viaja_en_el_prompt_de_sistema():
    """El prompt de sistema es fijo; el mensaje va como turno del usuario."""
    llm = FakeLLM(['{"crisis": false}'])

    await crisis.detect("un secreto muy personal", llm)

    assert "un secreto muy personal" not in llm.calls[0].system
    assert llm.calls[0].messages[-1]["content"] == "un secreto muy personal"
