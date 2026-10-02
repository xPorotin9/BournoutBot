"""Implementacion real de `LLMProvider` sobre DeepSeek.

DeepSeek expone una API compatible con la de OpenAI, asi que se consume con el
SDK `openai` apuntando `base_url` a `https://api.deepseek.com`. El mismo
archivo sirve para OpenAI, Groq o Together sin cambios: solo cambian las
variables de entorno (RNF-0007).

Este es el unico modulo del proyecto autorizado a importar el SDK.
"""

from typing import Any

from openai import APITimeoutError, AsyncOpenAI

from app.llm.base import LLMError, LLMProvider, LLMTimeout, Message


class DeepSeekProvider(LLMProvider):
    def __init__(self, api_key: str, base_url: str, model: str, timeout: float) -> None:
        self._model = model
        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=timeout)

    async def complete(
        self,
        system: str,
        messages: list[Message],
        *,
        json_mode: bool = False,
    ) -> str:
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [{"role": "system", "content": system}, *messages],
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        try:
            respuesta = await self._client.chat.completions.create(**payload)
        except APITimeoutError as exc:
            raise LLMTimeout(str(exc)) from exc
        except Exception as exc:
            raise LLMError(str(exc)) from exc

        return respuesta.choices[0].message.content or ""
