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

    # Panel del investigador (/admin). Sin las dos, el panel queda cerrado.
    admin_usuario: str = ""
    admin_clave: str = ""

    # Numero del bot para el boton "Escribele por WhatsApp" (solo digitos).
    numero_bot: str = ""

    # Contacto que aparece en la politica de privacidad publica (/privacidad).
    contacto_investigador: str = ""

    # --- Google Calendar (HU-10) -----------------------------------------
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = ""
    # Con esto se cifra el permiso de cada estudiante antes de guardarlo.
    token_secret: str = "cambiar-antes-del-piloto"
    zona_horaria: str = "America/Lima"
    # Minutos que una tarea espera el "si" antes de darse por abandonada.
    minutos_para_confirmar: int = 30
    # Con cuanta anticipacion se avisa de un compromiso (HU-13).
    minutos_anticipacion_recordatorio: int = 60

    @property
    def calendario_configurado(self) -> bool:
        return bool(
            self.google_client_id and self.google_client_secret and self.google_redirect_uri
        )

    @property
    def enlace_whatsapp(self) -> str | None:
        digitos = "".join(c for c in self.numero_bot if c.isdigit())
        return f"https://wa.me/{digitos}?text=Hola" if digitos else None

    @property
    def url_publica(self) -> str:
        """Direccion base del servidor, sacada de la URI de redireccion."""
        return self.google_redirect_uri.removesuffix("/oauth/google/callback").rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()
