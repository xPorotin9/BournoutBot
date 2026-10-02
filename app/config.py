"""Configuracion leida del entorno.

Ningun modulo debe llevar claves ni URLs escritas a mano: todo sale de aqui.
Eso es lo que hace cierto el RNF-0007 (independencia del proveedor de LLM):
pasar de DeepSeek a OpenAI, Groq o cualquier otro proveedor compatible es
cambiar `LLM_BASE_URL` y `LLM_MODEL` en el .env, sin tocar una linea de codigo.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- LLM -------------------------------------------------------------
    llm_api_key: str = ""
    llm_base_url: str = "https://api.deepseek.com"
    llm_model: str = "deepseek-flash"
    llm_timeout: float = 20.0

    # --- Base de datos ---------------------------------------------------
    database_url: str = "sqlite:///./chatbot.db"
    history_turns: int = 8

    # --- WhatsApp Cloud API ----------------------------------------------
    whatsapp_token: str = ""
    whatsapp_phone_id: str = ""
    whatsapp_verify_token: str = ""

    # --- Privacidad y crisis ---------------------------------------------
    privacy_salt: str = "cambiar-antes-del-piloto"
    contacto_psicologia_univ: str = "el servicio de apoyo psicologico de la universidad"


@lru_cache
def get_settings() -> Settings:
    return Settings()
