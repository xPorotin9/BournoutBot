"""Fase 8 - webhook de WhatsApp (HU-01).

Dos cosas se cuidan aqui por encima de todo:

- El POST responde 200 rapido y procesa despues. Meta corta a los pocos
  segundos y reintenta si no recibe el 200 a tiempo.
- Ningun payload raro puede devolver un 500, porque Meta reintentaria el mismo
  mensaje en bucle.
"""

import pytest
from fastapi.testclient import TestClient

from app import deps
from app.config import Settings
from app.fallback import NO_ES_TEXTO
from app.llm.fake import FakeLLM
from app.main import app
from app.storage.db import make_engine, make_session_factory
from tests.whatsapp.test_payloads import PAYLOAD_ESTADO, PAYLOAD_IMAGEN, PAYLOAD_TEXTO

VERIFY_TOKEN = "token-de-verificacion"


class WhatsAppFalso:
    def __init__(self):
        self.enviados: list[tuple[str, str]] = []

    async def send_text(self, to: str, texto: str) -> bool:
        self.enviados.append((to, texto))
        return True


@pytest.fixture()
def config():
    return Settings(
        _env_file=None,
        whatsapp_verify_token=VERIFY_TOKEN,
        history_turns=5,
        contacto_psicologia_univ="Bienestar ULS, anexo 204",
    )


@pytest.fixture()
def wa():
    return WhatsAppFalso()


@pytest.fixture()
def llm():
    return FakeLLM()


@pytest.fixture()
def client(config, wa, llm):
    engine = make_engine("sqlite:///:memory:")
    factory = make_session_factory(engine)

    app.dependency_overrides[deps.get_settings_dep] = lambda: config
    app.dependency_overrides[deps.get_session_factory] = lambda: factory
    app.dependency_overrides[deps.get_llm] = lambda: llm
    # Sin esto se usaria el calendario real si el .env local trae las claves de Google.
    app.dependency_overrides[deps.get_calendar] = lambda: None
    app.dependency_overrides[deps.get_whatsapp_client] = lambda: wa

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()
    engine.dispose()


# --- GET /webhook: verificacion de Meta ------------------------------------


def test_meta_verifica_el_webhook_y_recibe_el_challenge_de_vuelta(client):
    r = client.get(
        "/webhook",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": VERIFY_TOKEN,
            "hub.challenge": "1158201444",
        },
    )

    assert r.status_code == 200
    assert r.text == "1158201444"


def test_un_token_de_verificacion_equivocado_recibe_403(client):
    r = client.get(
        "/webhook",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "token-falso",
            "hub.challenge": "1158201444",
        },
    )

    assert r.status_code == 403


def test_un_modo_distinto_de_subscribe_tambien_recibe_403(client):
    r = client.get(
        "/webhook",
        params={
            "hub.mode": "unsubscribe",
            "hub.verify_token": VERIFY_TOKEN,
            "hub.challenge": "1",
        },
    )

    assert r.status_code == 403


# --- POST /webhook: mensajes entrantes -------------------------------------


def test_un_mensaje_de_texto_recibe_la_respuesta_del_chatbot(client, wa):
    r = client.post("/webhook", json=PAYLOAD_TEXTO)

    assert r.status_code == 200
    assert len(wa.enviados) == 1
    destino, texto = wa.enviados[0]
    assert destino == "51987654321"
    # Usuario nuevo: lo primero que recibe es la presentacion (HU-17).
    assert "inteligencia artificial" in texto


def test_hu01_un_mensaje_que_no_es_texto_recibe_el_aviso(client, wa):
    r = client.post("/webhook", json=PAYLOAD_IMAGEN)

    assert r.status_code == 200
    assert wa.enviados == [("51987654321", NO_ES_TEXTO)]


def test_un_aviso_de_entrega_no_genera_ninguna_respuesta(client, wa):
    r = client.post("/webhook", json=PAYLOAD_ESTADO)

    assert r.status_code == 200
    assert wa.enviados == []


@pytest.mark.parametrize("basura", [{}, {"entry": None}, {"entry": [{"changes": "no"}]}, []])
def test_un_payload_raro_responde_200_y_no_revienta(client, wa, basura):
    r = client.post("/webhook", json=basura)

    assert r.status_code == 200
    assert wa.enviados == []


def test_meta_reintenta_el_mismo_mensaje_y_no_se_responde_dos_veces(client, wa):
    """Meta reenvia el webhook si cree que no llego. El id del mensaje lo delata."""
    client.post("/webhook", json=PAYLOAD_TEXTO)
    client.post("/webhook", json=PAYLOAD_TEXTO)

    assert len(wa.enviados) == 1


def test_el_numero_no_se_guarda_en_claro_en_la_base(client, wa, config):
    from app.privacy import hash_wa_number
    from app.storage.models import User

    client.post("/webhook", json=PAYLOAD_TEXTO)

    factory = app.dependency_overrides[deps.get_session_factory]()
    with factory() as session:
        guardados = [u.wa_hash for u in session.query(User).all()]

    assert "51987654321" not in guardados
    assert hash_wa_number("51987654321", config.privacy_salt) in guardados


# --- GET /privacidad: politica de privacidad publica ------------------------


def test_la_politica_de_privacidad_es_una_pagina_publica(client):
    r = client.get("/privacidad")

    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    texto = r.text
    assert "Política de privacidad" in texto
    assert "Ley N.º 29733" in texto
    assert "código" in texto  # el numero se guarda como hash
    assert "nunca el texto" in texto  # crisis sin contenido (RNF-0003)
    assert "Google Calendar" in texto


def test_la_politica_muestra_el_contacto_del_investigador_si_esta_configurado(client, config):
    config.contacto_investigador = "investigador@universidad.edu.pe"

    r = client.get("/privacidad")

    assert "investigador@universidad.edu.pe" in r.text


def test_sin_contacto_configurado_la_politica_indica_pedirlo_por_el_chat(client, config):
    config.contacto_investigador = ""

    r = client.get("/privacidad")

    assert "escribiéndole al chatbot" in r.text


# --- HU-13: numero cifrado y GET /recordatorios -------------------------------


def _usuarios(client):
    from app.storage.models import User

    factory = app.dependency_overrides[deps.get_session_factory]()
    with factory() as session:
        return session.query(User).all()


def test_antes_del_consentimiento_no_se_guarda_el_numero(client):
    client.post("/webhook", json=PAYLOAD_TEXTO)

    assert all(u.wa_cifrado is None for u in _usuarios(client))


def test_despues_del_consentimiento_el_numero_se_guarda_cifrado(client, config, llm):
    from app.calendar import seguridad
    from app.privacy import hash_wa_number
    from app.storage import repo

    factory = app.dependency_overrides[deps.get_session_factory]()
    with factory() as session:
        u = repo.get_or_create_user(session, hash_wa_number("51987654321", config.privacy_salt))
        repo.registrar_consentimiento(session, u.id)
    llm.queue('{"crisis": false}', '{"emocion": "estres", "confianza": 0.9}', "Te leo.")

    client.post("/webhook", json=PAYLOAD_TEXTO)

    (u,) = _usuarios(client)
    assert u.wa_cifrado is not None
    assert "51987654321" not in u.wa_cifrado
    assert seguridad.descifrar(u.wa_cifrado, config.token_secret) == "51987654321"


def test_get_recordatorios_responde_cuantos_envio(client):
    r = client.get("/recordatorios")

    assert r.status_code == 200
    assert r.json() == {"enviados": 0}


# --- HU-15: panel del investigador (/admin) -----------------------------------


def _con_admin(config):
    config.admin_usuario = "JoMachaca"
    config.admin_clave = "clave-de-prueba*"


def _entrar(client, usuario="JoMachaca", clave="clave-de-prueba*"):
    return client.post(
        "/admin/login",
        data={"usuario": usuario, "clave": clave},
        follow_redirects=False,
    )


def test_la_direccion_antigua_de_estadisticas_lleva_al_panel(client):
    r = client.get("/estadisticas", follow_redirects=False)

    assert r.status_code == 307
    assert r.headers["location"] == "/admin"


def test_sin_sesion_el_panel_pide_usuario_y_contrasena(client, config):
    _con_admin(config)

    r = client.get("/admin")

    assert r.status_code == 200
    assert "Contraseña" in r.text
    assert "Estadísticas de uso" not in r.text


def test_con_credenciales_correctas_entra_y_ve_los_conteos(client, config):
    _con_admin(config)

    r = _entrar(client)
    assert r.status_code == 303
    assert "httponly" in r.headers["set-cookie"].lower()

    panel = client.get("/admin")
    assert "Estadísticas de uso" in panel.text
    assert "Hola, JoMachaca" in panel.text


def test_con_credenciales_incorrectas_no_entra(client, config):
    _con_admin(config)

    r = _entrar(client, clave="otra")

    assert r.status_code == 401
    assert "incorrectos" in r.text
    assert "Estadísticas de uso" not in client.get("/admin").text


def test_sin_credenciales_configuradas_el_panel_queda_cerrado(client, config):
    config.admin_usuario = ""
    config.admin_clave = ""

    assert _entrar(client, usuario="", clave="").status_code == 503


def test_tras_cinco_intentos_fallidos_espera(client, config):
    _con_admin(config)
    for _ in range(5):
        _entrar(client, clave="mal")

    r = _entrar(client)

    assert r.status_code == 429


def test_las_descargas_piden_sesion(client, config):
    _con_admin(config)

    assert client.get("/admin/estadisticas.json").status_code == 401
    assert client.get("/admin/estadisticas.csv", follow_redirects=False).status_code == 303


def test_con_sesion_se_descarga_el_csv_y_el_json(client, config):
    _con_admin(config)
    _entrar(client)

    csv = client.get("/admin/estadisticas.csv")
    assert csv.headers["content-type"].startswith("text/csv")
    assert "attachment" in csv.headers["content-disposition"]
    assert csv.text.lstrip("﻿").startswith("semana_desde;mensajes")

    datos = client.get("/admin/estadisticas.json").json()
    assert set(datos) >= {"usuarios", "mensajes", "agenda", "crisis", "por_semana"}


def test_cerrar_sesion_borra_la_cookie(client, config):
    _con_admin(config)
    _entrar(client)

    client.post("/admin/salir", follow_redirects=False)

    assert "Estadísticas de uso" not in client.get("/admin").text


# --- paginas publicas ----------------------------------------------------------


def test_el_inicio_explica_el_bot_y_enlaza_whatsapp(client, config):
    config.numero_bot = "+1 555 192 9828"

    r = client.get("/")

    assert r.status_code == 200
    assert "https://wa.me/15551929828?text=Hola" in r.text
    assert "/admin" not in r.text


def test_una_direccion_que_no_existe_muestra_una_pagina_amable(client):
    r = client.get("/no-existe")

    assert r.status_code == 404
    assert "aquí no hay nada" in r.text


def test_abrir_el_webhook_en_el_navegador_no_muestra_un_texto_seco(client):
    r = client.get("/webhook")

    assert r.status_code == 403
    assert r.headers["content-type"].startswith("text/html")
