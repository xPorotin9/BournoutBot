"""Fase 1 - configuracion leida del entorno (RNF-0007)."""

from app.config import Settings


def test_valores_por_defecto_apuntan_a_deepseek():
    s = Settings(_env_file=None)
    assert s.llm_base_url == "https://api.deepseek.com"
    assert s.llm_model == "deepseek-flash"
    assert s.llm_timeout > 0
    assert s.history_turns > 0


def test_las_variables_de_entorno_pisan_los_valores_por_defecto(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "clave-de-prueba")
    monkeypatch.setenv("LLM_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setenv("LLM_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("LLM_TIMEOUT", "5")
    monkeypatch.setenv("HISTORY_TURNS", "3")

    s = Settings(_env_file=None)

    assert s.llm_api_key == "clave-de-prueba"
    assert s.llm_base_url == "https://api.openai.com/v1"
    assert s.llm_model == "gpt-4o-mini"
    assert s.llm_timeout == 5
    assert s.history_turns == 3


def test_cambiar_de_proveedor_no_exige_tocar_codigo():
    """RNF-0007: la unica diferencia entre proveedores son datos de configuracion."""
    deepseek = Settings(
        _env_file=None, llm_base_url="https://api.deepseek.com", llm_model="deepseek-flash"
    )
    openai = Settings(
        _env_file=None, llm_base_url="https://api.openai.com/v1", llm_model="gpt-4o-mini"
    )

    assert deepseek.llm_base_url != openai.llm_base_url
    assert type(deepseek) is type(openai)


def test_google_calendar_viene_sin_credenciales_y_con_la_zona_de_lima():
    s = Settings(_env_file=None)

    assert s.google_client_id == ""
    assert s.google_client_secret == ""
    assert s.zona_horaria == "America/Lima"
    assert s.calendario_configurado is False


def test_con_las_tres_variables_de_google_el_calendario_queda_configurado():
    s = Settings(
        _env_file=None,
        google_client_id="id",
        google_client_secret="secreto",
        google_redirect_uri="http://localhost:8000/oauth/google/callback",
    )

    assert s.calendario_configurado is True
    assert s.url_publica == "http://localhost:8000"
