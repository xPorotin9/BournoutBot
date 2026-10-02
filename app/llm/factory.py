"""Construye el proveedor de LLM a partir de la configuracion.

Es el unico punto del proyecto donde se elige una implementacion concreta.
El resto del codigo recibe un `LLMProvider` y no sabe -ni le importa- si
detras hay DeepSeek, OpenAI o un doble de prueba (RNF-0007).
"""

from app.config import Settings
from app.llm.base import LLMProvider
from app.llm.deepseek_provider import DeepSeekProvider


def make_llm(settings: Settings) -> LLMProvider:
    return DeepSeekProvider(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        timeout=settings.llm_timeout,
    )
