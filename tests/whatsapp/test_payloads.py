"""Lectura de los payloads de la WhatsApp Cloud API.

Los ejemplos siguen la forma que documenta Meta. Lo importante aqui es que
nada de lo que llegue por el webhook pueda tumbar el servidor: si Meta manda
algo que no entendemos, se ignora y se responde 200, porque un 500 hace que
Meta reintente el mismo mensaje una y otra vez.
"""

from app.whatsapp.payloads import extraer_mensajes


def _envoltura(value: dict) -> dict:
    return {
        "object": "whatsapp_business_account",
        "entry": [{"id": "108...", "changes": [{"value": value, "field": "messages"}]}],
    }


PAYLOAD_TEXTO = _envoltura(
    {
        "messaging_product": "whatsapp",
        "metadata": {"display_phone_number": "51999000111", "phone_number_id": "1234567890"},
        "contacts": [{"profile": {"name": "Jose"}, "wa_id": "51987654321"}],
        "messages": [
            {
                "from": "51987654321",
                "id": "wamid.HBgLNTE5ODc2NTQzMjE=",
                "timestamp": "1758412800",
                "type": "text",
                "text": {"body": "tengo tres examenes y no duermo"},
            }
        ],
    }
)

PAYLOAD_IMAGEN = _envoltura(
    {
        "messaging_product": "whatsapp",
        "metadata": {"display_phone_number": "51999000111", "phone_number_id": "1234567890"},
        "contacts": [{"profile": {"name": "Jose"}, "wa_id": "51987654321"}],
        "messages": [
            {
                "from": "51987654321",
                "id": "wamid.imagen",
                "timestamp": "1758412800",
                "type": "image",
                "image": {"id": "999", "mime_type": "image/jpeg"},
            }
        ],
    }
)

PAYLOAD_ESTADO = _envoltura(
    {
        "messaging_product": "whatsapp",
        "metadata": {"display_phone_number": "51999000111", "phone_number_id": "1234567890"},
        "statuses": [
            {
                "id": "wamid.HBgLNTE5ODc2NTQzMjE=",
                "status": "delivered",
                "timestamp": "1758412801",
                "recipient_id": "51987654321",
            }
        ],
    }
)


def test_lee_un_mensaje_de_texto():
    mensajes = extraer_mensajes(PAYLOAD_TEXTO)

    assert len(mensajes) == 1
    m = mensajes[0]
    assert m.wa_id == "51987654321"
    assert m.tipo == "text"
    assert m.texto == "tengo tres examenes y no duermo"
    assert m.message_id == "wamid.HBgLNTE5ODc2NTQzMjE="


def test_lee_un_mensaje_que_no_es_texto_sin_perder_el_remitente():
    mensajes = extraer_mensajes(PAYLOAD_IMAGEN)

    assert len(mensajes) == 1
    assert mensajes[0].tipo == "image"
    assert mensajes[0].texto is None
    assert mensajes[0].wa_id == "51987654321"


def test_los_avisos_de_entrega_no_son_mensajes():
    assert extraer_mensajes(PAYLOAD_ESTADO) == []


def test_un_payload_con_varios_mensajes_los_devuelve_todos():
    payload = _envoltura(
        {
            "messages": [
                {"from": "51987654321", "id": "a", "type": "text", "text": {"body": "uno"}},
                {"from": "51987654322", "id": "b", "type": "text", "text": {"body": "dos"}},
            ]
        }
    )

    assert [m.texto for m in extraer_mensajes(payload)] == ["uno", "dos"]


def test_un_payload_raro_no_lanza_excepciones():
    for basura in [{}, {"entry": None}, {"entry": [{}]}, {"entry": [{"changes": "no"}]}, []]:
        assert extraer_mensajes(basura) == []
