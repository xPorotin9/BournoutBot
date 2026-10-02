"""El armado del proveedor es el unico lugar que elige una implementacion."""

from app.config import Settings
from app.llm.base import LLMProvider
from app.llm.deepseek_provider import DeepSeekProvider
from app.llm.factory import make_llm


def test_devuelve_un_llmprovider_armado_con_la_configuracion():
    settings = Settings(
        _env_file=None,
        llm_api_key="clave",
        llm_base_url="https://api.deepseek.com",
        llm_model="deepseek-flash",
        llm_timeout=7,
    )

    llm = make_llm(settings)

    assert isinstance(llm, LLMProvider)
    assert isinstance(llm, DeepSeekProvider)
    assert llm._model == "deepseek-flash"
