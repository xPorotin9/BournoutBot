"""Dependencias de la aplicacion web.

Cada una devuelve un objeto que el resto del codigo usa sin saber como se
construyo. En las pruebas se reemplazan con `app.dependency_overrides`, que es
la forma de FastAPI de inyectar dobles sin tocar el codigo de produccion.
"""

from functools import lru_cache

from sqlalchemy.orm import Session, sessionmaker

from app.calendar.base import CalendarProvider
from app.calendar.google import GoogleCalendar
from app.config import Settings, get_settings
from app.llm.base import LLMProvider
from app.llm.factory import make_llm
from app.storage.db import make_engine, make_session_factory
from app.whatsapp.client import WhatsAppClient


def get_settings_dep() -> Settings:
    return get_settings()


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    settings = get_settings()
    return make_session_factory(make_engine(settings.database_url))


@lru_cache
def get_llm() -> LLMProvider:
    return make_llm(get_settings())


@lru_cache
def get_whatsapp_client() -> WhatsAppClient:
    settings = get_settings()
    return WhatsAppClient(token=settings.whatsapp_token, phone_id=settings.whatsapp_phone_id)


def make_calendar(settings: Settings) -> CalendarProvider | None:
    """None si faltan las credenciales: el bot sigue andando sin el modulo de tareas."""
    if not settings.calendario_configurado:
        return None
    return GoogleCalendar(
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        redirect_uri=settings.google_redirect_uri,
    )


@lru_cache
def get_calendar() -> CalendarProvider | None:
    return make_calendar(get_settings())
