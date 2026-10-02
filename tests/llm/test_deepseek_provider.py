"""Fase 1 - DeepSeekProvider. Nunca toca la API real: el cliente va mockeado."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.llm.base import LLMError, LLMTimeout
from app.llm.deepseek_provider import DeepSeekProvider


def _respuesta_falsa(texto: str) -> MagicMock:
    mensaje = MagicMock()
    mensaje.content = texto
    eleccion = MagicMock()
    eleccion.message = mensaje
    respuesta = MagicMock()
    respuesta.choices = [eleccion]
    return respuesta


def _provider_con_cliente(cliente: MagicMock) -> DeepSeekProvider:
    p = DeepSeekProvider(
        api_key="x", base_url="https://api.deepseek.com", model="deepseek-flash", timeout=5
    )
    p._client = cliente
    return p


async def test_arma_la_llamada_con_el_system_delante_y_devuelve_el_texto():
    cliente = MagicMock()
    cliente.chat.completions.create = AsyncMock(return_value=_respuesta_falsa("hola, te leo"))
    provider = _provider_con_cliente(cliente)

    salida = await provider.complete(
        "eres empatico", [{"role": "user", "content": "estoy cansado"}]
    )

    assert salida == "hola, te leo"
    enviado = cliente.chat.completions.create.call_args.kwargs
    assert enviado["model"] == "deepseek-flash"
    assert enviado["messages"][0] == {"role": "system", "content": "eres empatico"}
    assert enviado["messages"][1] == {"role": "user", "content": "estoy cansado"}


async def test_un_timeout_del_sdk_se_traduce_a_LLMTimeout():
    from openai import APITimeoutError

    cliente = MagicMock()
    cliente.chat.completions.create = AsyncMock(side_effect=APITimeoutError(request=MagicMock()))
    provider = _provider_con_cliente(cliente)

    with pytest.raises(LLMTimeout):
        await provider.complete("sys", [])


async def test_cualquier_otro_fallo_se_traduce_a_LLMError():
    cliente = MagicMock()
    cliente.chat.completions.create = AsyncMock(side_effect=ValueError("algo raro"))
    provider = _provider_con_cliente(cliente)

    with pytest.raises(LLMError):
        await provider.complete("sys", [])


async def test_una_respuesta_vacia_no_revienta():
    cliente = MagicMock()
    cliente.chat.completions.create = AsyncMock(return_value=_respuesta_falsa(None))
    provider = _provider_con_cliente(cliente)

    assert await provider.complete("sys", []) == ""


async def test_puede_pedir_salida_en_json_cuando_el_modulo_lo_necesita():
    """El clasificador emocional y el detector de crisis piden JSON estricto."""
    cliente = MagicMock()
    cliente.chat.completions.create = AsyncMock(
        return_value=_respuesta_falsa('{"emocion": "estres"}')
    )
    provider = _provider_con_cliente(cliente)

    await provider.complete("sys", [], json_mode=True)

    enviado = cliente.chat.completions.create.call_args.kwargs
    assert enviado["response_format"] == {"type": "json_object"}
