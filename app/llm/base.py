"""Interfaz unica de acceso al LLM (RNF-0007).

Ningun modulo del chatbot importa el SDK de un proveedor. Todos hablan con
`LLMProvider`. Hoy hay dos implementaciones: `DeepSeekProvider` (produccion) y
`FakeLLM` (pruebas). Agregar un proveedor nuevo es escribir otra clase.
"""

from abc import ABC, abstractmethod
from typing import TypedDict


class Message(TypedDict):
    """Un turno de la conversacion tal como lo espera la API del proveedor."""

    role: str
    content: str


class LLMError(Exception):
    """El proveedor del LLM no pudo atender la peticion."""


class LLMTimeout(LLMError):
    """El proveedor no respondio dentro del tiempo configurado."""


class LLMProvider(ABC):
    @abstractmethod
    async def complete(
        self,
        system: str,
        messages: list[Message],
        *,
        json_mode: bool = False,
    ) -> str:
        """Devuelve la respuesta del modelo como texto plano.

        `json_mode` lo usan el clasificador emocional y el detector de crisis,
        que necesitan una respuesta estrictamente en JSON.
        """
