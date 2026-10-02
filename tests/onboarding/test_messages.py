"""Los textos del onboarding tienen que decir ciertas cosas si o si."""

from app.onboarding import messages
from app.text import normalizar


def test_la_presentacion_aclara_que_es_una_ia_y_que_no_reemplaza_a_un_profesional():
    """HU-17 / PU-01. El 44% de la encuesta preferiria hablar con una persona real:
    por eso esto va en el primer mensaje y no en letra chica."""
    texto = normalizar(messages.PRESENTACION)
    assert "inteligencia artificial" in texto or "chatbot" in texto
    assert "no soy una persona" in texto or "no es una persona" in texto
    assert "no reemplazo" in texto or "no reemplaza" in texto
    assert "psicolog" in texto


def test_el_aviso_de_privacidad_explica_que_se_guarda_y_pide_el_consentimiento():
    """HU-16 / PU-02. El 56% de la encuesta dio la privacidad como motivo de abandono."""
    texto = normalizar(messages.PRIVACIDAD)
    assert "guardo" in texto or "guarda" in texto
    assert "acepto" in texto


def test_los_mensajes_son_cortos_para_whatsapp():
    for nombre, texto in vars(messages).items():
        if nombre.isupper() and isinstance(texto, str):
            assert len(texto) <= 900, f"{nombre} es demasiado largo para WhatsApp"
