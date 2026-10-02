"""Fase 1 - FakeLLM: el doble de prueba que usan todas las demas pruebas."""

import pytest

from app.llm.base import LLMError, LLMTimeout
from app.llm.fake import FakeLLM


async def test_devuelve_las_respuestas_en_el_orden_encolado():
    llm = FakeLLM(["primera", "segunda"])

    assert await llm.complete("sys", [{"role": "user", "content": "hola"}]) == "primera"
    assert await llm.complete("sys", [{"role": "user", "content": "hola"}]) == "segunda"


async def test_registra_lo_que_recibio_para_poder_inspeccionarlo():
    llm = FakeLLM(["ok"])
    mensajes = [{"role": "user", "content": "tengo tres examenes"}]

    await llm.complete("eres un asistente", mensajes)

    assert len(llm.calls) == 1
    assert llm.calls[0].system == "eres un asistente"
    assert llm.calls[0].messages == mensajes


async def test_puede_simular_un_timeout():
    llm = FakeLLM()
    llm.queue_timeout()

    with pytest.raises(LLMTimeout):
        await llm.complete("sys", [])


async def test_puede_simular_un_error_del_proveedor():
    llm = FakeLLM()
    llm.queue_error("se cayo la API")

    with pytest.raises(LLMError):
        await llm.complete("sys", [])


async def test_mezcla_respuestas_y_fallos_en_la_misma_cola():
    """Sirve para probar reintentos: primero falla, despues responde."""
    llm = FakeLLM()
    llm.queue_timeout()
    llm.queue("ya respondo")

    with pytest.raises(LLMTimeout):
        await llm.complete("sys", [])
    assert await llm.complete("sys", []) == "ya respondo"


async def test_avisa_claramente_si_la_prueba_olvido_encolar_una_respuesta():
    llm = FakeLLM()

    with pytest.raises(RuntimeError, match="sin respuestas"):
        await llm.complete("sys", [])
