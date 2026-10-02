"""Doble de prueba del LLM.

Regla del proyecto: ninguna prueba llama a la API real. Las pruebas encolan las
respuestas que quieren y ademas pueden inspeccionar que prompt recibio el
modelo, que es como se verifican los casos PU-12, PU-13 y PU-14.
"""

from collections import deque
from dataclasses import dataclass

from app.llm.base import LLMError, LLMProvider, LLMTimeout, Message


@dataclass(frozen=True)
class Call:
    """Registro de una llamada, para poder afirmar sobre ella en las pruebas."""

    system: str
    messages: list[Message]
    json_mode: bool = False


class FakeLLM(LLMProvider):
    def __init__(self, responses: list[str] | None = None) -> None:
        self._cola: deque[str | Exception] = deque(responses or [])
        self.calls: list[Call] = []

    def queue(self, *respuestas: str) -> None:
        self._cola.extend(respuestas)

    def queue_timeout(self, mensaje: str = "timeout simulado") -> None:
        self._cola.append(LLMTimeout(mensaje))

    def queue_error(self, mensaje: str = "error simulado") -> None:
        self._cola.append(LLMError(mensaje))

    async def complete(
        self,
        system: str,
        messages: list[Message],
        *,
        json_mode: bool = False,
    ) -> str:
        self.calls.append(Call(system=system, messages=list(messages), json_mode=json_mode))
        if not self._cola:
            raise RuntimeError(
                "FakeLLM sin respuestas en cola: la prueba debe encolar una con queue()."
            )
        siguiente = self._cola.popleft()
        if isinstance(siguiente, Exception):
            raise siguiente
        return siguiente
