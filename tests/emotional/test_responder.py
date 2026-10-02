"""Fase 6 - respuesta empatica y seguimiento (HU-05, HU-06). PU-12 a PU-14."""

from app.emotional.responder import MAX_PALABRAS, responder
from app.llm.fake import FakeLLM
from app.storage import repo


def _usuario(session):
    return repo.get_or_create_user(session, "hash-de-prueba")


# --- PU-12 -----------------------------------------------------------------


async def test_pu12_el_prompt_de_sistema_incluye_la_emocion_detectada(session):
    u = _usuario(session)
    repo.save_message(session, u.id, "user", "me siento vacio ultimamente", emocion="tristeza")
    llm = FakeLLM(["Te leo. Quieres contarme que paso?"])

    await responder(session, u.id, "tristeza", llm, history_turns=8)

    assert "tristeza" in llm.calls[0].system


async def test_pu12_la_respuesta_queda_guardada_en_el_historial(session):
    u = _usuario(session)
    repo.save_message(session, u.id, "user", "me siento vacio", emocion="tristeza")
    llm = FakeLLM(["Te leo, cuentame mas."])

    texto = await responder(session, u.id, "tristeza", llm, history_turns=8)

    historial = repo.get_recent_history(session, u.id, 10)
    assert texto == "Te leo, cuentame mas."
    assert historial[-1].rol == "assistant"
    assert historial[-1].texto == "Te leo, cuentame mas."


# --- PU-13 -----------------------------------------------------------------


async def test_pu13_el_prompt_lleva_el_historial_reciente(session):
    u = _usuario(session)
    repo.save_message(session, u.id, "user", "manana expongo mi tesis")
    repo.save_message(session, u.id, "assistant", "Como te sientes con eso?")
    repo.save_message(session, u.id, "user", "pues eso mismo, sigo nervioso")
    llm = FakeLLM(["Se nota que te pesa la exposicion."])

    await responder(session, u.id, "ansiedad", llm, history_turns=8)

    enviados = [m["content"] for m in llm.calls[0].messages]
    assert "manana expongo mi tesis" in enviados
    assert "Como te sientes con eso?" in enviados
    assert enviados[-1] == "pues eso mismo, sigo nervioso"


async def test_pu13_los_roles_llegan_como_los_espera_la_api(session):
    u = _usuario(session)
    repo.save_message(session, u.id, "user", "hola")
    repo.save_message(session, u.id, "assistant", "hola, te leo")
    repo.save_message(session, u.id, "user", "estoy cansado")
    llm = FakeLLM(["Cuentame."])

    await responder(session, u.id, "cansancio", llm, history_turns=8)

    assert [m["role"] for m in llm.calls[0].messages] == ["user", "assistant", "user"]


# --- PU-14 -----------------------------------------------------------------


async def test_pu14_si_el_historial_supera_el_limite_solo_van_los_ultimos_n(session):
    u = _usuario(session)
    for i in range(20):
        repo.save_message(session, u.id, "user", "mensaje " + str(i))
    llm = FakeLLM(["ok"])

    await responder(session, u.id, "neutro", llm, history_turns=5)

    enviados = [m["content"] for m in llm.calls[0].messages]
    assert len(enviados) == 5
    assert enviados == ["mensaje 15", "mensaje 16", "mensaje 17", "mensaje 18", "mensaje 19"]


# --- forma de la respuesta (HU-05) -----------------------------------------


async def test_una_respuesta_larguisima_se_recorta_a_tamano_de_whatsapp(session):
    u = _usuario(session)
    repo.save_message(session, u.id, "user", "hola")
    larga = " ".join("palabra" + str(i) for i in range(200)) + "."
    llm = FakeLLM([larga])

    texto = await responder(session, u.id, "neutro", llm, history_turns=8)

    assert len(texto.split()) <= MAX_PALABRAS


async def test_el_recorte_no_corta_a_la_mitad_de_una_frase(session):
    u = _usuario(session)
    repo.save_message(session, u.id, "user", "hola")
    frases = " ".join(["Esta es una frase completa."] * 40)
    llm = FakeLLM([frases])

    texto = await responder(session, u.id, "neutro", llm, history_turns=8)

    assert texto.endswith(".")


async def test_si_el_llm_falla_responde_algo_util_en_vez_de_reventar(session):
    u = _usuario(session)
    repo.save_message(session, u.id, "user", "hola")
    llm = FakeLLM()
    llm.queue_error("la API no responde")

    texto = await responder(session, u.id, "neutro", llm, history_turns=8)

    assert texto
    assert repo.get_recent_history(session, u.id, 10)[-1].texto == texto
