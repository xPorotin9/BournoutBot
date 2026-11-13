"""Plan de pruebas (Evidencia 3), caja negra.

CN-01..06 -> particiones de equivalencia del filtro de crisis
VL-02, VL-03 -> valores limite (recorte de 80 palabras, memoria de 500 ids)
TE-01..09 -> transiciones de estado del onboarding
"""

import pytest

from app.emotional import crisis
from app.emotional.responder import MAX_PALABRAS, _recortar
from app.llm.fake import FakeLLM
from app.onboarding import messages
from app.onboarding.flow import procesar
from app.storage import repo
from app.storage.models import EstadoOnboarding as E
from app.whatsapp.dedup import MemoriaDeMensajes

# ---- CN: particiones de equivalencia -------------------------------------


@pytest.mark.parametrize(
    ("id_caso", "texto", "esperado"),
    [
        ("CN-01", "ya no quiero vivir", True),
        ("CN-02", "me muero de risa con este meme", False),
        ("CN-03", "tengo mucha tarea y estoy cansado", False),
        ("CN-04", "", False),
        ("CN-06", "ME QUIERO MORIR", True),
    ],
)
def test_cn_filtro_local(id_caso, texto, esperado):
    assert crisis.filtro_local(texto) is esperado, id_caso


async def test_cn05_riesgo_implicito_lo_detecta_el_llm():
    llm = FakeLLM(['{"crisis": true}'])
    r = await crisis.detect("siento que ya nadie me va a extrañar si no estoy", llm)
    assert r.hay_crisis is True
    assert r.tipo_senal == "llm"


# ---- VL: valores limite ---------------------------------------------------


@pytest.mark.parametrize(
    ("n", "se_recorta"),
    [(MAX_PALABRAS - 1, False), (MAX_PALABRAS, False), (MAX_PALABRAS + 1, True)],
)
def test_vl02_recorte_de_respuesta(n, se_recorta):
    texto = " ".join(["palabra"] * n)
    salida = _recortar(texto)
    cuantas = len(salida.replace("…", "").split())
    assert (cuantas < n) is se_recorta
    assert cuantas <= MAX_PALABRAS


def test_vl03_memoria_de_mensajes_500_501():
    mem = MemoriaDeMensajes(capacidad=500)
    for i in range(500):
        assert mem.ya_visto(f"id{i}") is False
    assert mem.ya_visto("id0") is True  # 500: aun recuerda el primero
    assert mem.ya_visto("id500") is False  # 501: entra y expulsa id0
    assert mem.ya_visto("id0") is False  # ya olvidado


# ---- TE: transiciones de estado -------------------------------------------


@pytest.fixture()
def usuario(session):
    return repo.get_or_create_user(session, "hash-plan")


def _en(session, usuario, estado):
    repo.set_estado_onboarding(session, usuario.id, estado)


def test_te01_nuevo_a_presentado(session, usuario):
    r = procesar(session, usuario, "hola")
    assert usuario.estado_onboarding == E.PRESENTADO and r.reply == messages.PRESENTACION


def test_te02_presentado_a_privacidad(session, usuario):
    _en(session, usuario, E.PRESENTADO)
    r = procesar(session, usuario, "ok")
    assert usuario.estado_onboarding == E.PRIVACIDAD_MOSTRADA and r.reply == messages.PRIVACIDAD


def test_te03_privacidad_a_aceptado(session, usuario):
    _en(session, usuario, E.PRIVACIDAD_MOSTRADA)
    r = procesar(session, usuario, "acepto")
    assert usuario.estado_onboarding == E.ACEPTADO and r.reply == messages.BIENVENIDA


def test_te04_privacidad_a_rechazado(session, usuario):
    _en(session, usuario, E.PRIVACIDAD_MOSTRADA)
    r = procesar(session, usuario, "no acepto")
    assert usuario.estado_onboarding == E.RECHAZADO and r.reply == messages.DESPEDIDA


def test_te05_privacidad_ambigua_se_queda(session, usuario):
    _en(session, usuario, E.PRIVACIDAD_MOSTRADA)
    r = procesar(session, usuario, "mmm no se")
    assert usuario.estado_onboarding == E.PRIVACIDAD_MOSTRADA
    assert r.reply == messages.PEDIR_CONFIRMACION


def test_te06_rechazado_puede_aceptar_despues(session, usuario):
    _en(session, usuario, E.RECHAZADO)
    r = procesar(session, usuario, "acepto")
    assert usuario.estado_onboarding == E.ACEPTADO and r.reply == messages.BIENVENIDA


def test_te07_rechazado_que_insiste_sigue_bloqueado(session, usuario):
    _en(session, usuario, E.RECHAZADO)
    r = procesar(session, usuario, "no")
    assert usuario.estado_onboarding == E.RECHAZADO and r.reply == messages.BLOQUEADO


def test_te08_aceptado_deja_pasar_el_mensaje(session, usuario):
    _en(session, usuario, E.ACEPTADO)
    r = procesar(session, usuario, "hola")
    assert r.continuar is True and r.reply is None


def test_te09_primer_mensaje_acepto_no_da_consentimiento(session, usuario):
    r = procesar(session, usuario, "acepto")
    assert usuario.estado_onboarding == E.PRESENTADO
    assert r.continuar is False
