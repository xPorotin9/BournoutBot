"""Cliente de envio de la WhatsApp Cloud API. Nunca llama a Meta de verdad."""

from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from app.whatsapp.client import WhatsAppClient


def _cliente_con_http(respuesta_status: int = 200) -> tuple[WhatsAppClient, MagicMock]:
    http = MagicMock()
    respuesta = MagicMock()
    respuesta.status_code = respuesta_status
    respuesta.text = "{}"
    http.post = AsyncMock(return_value=respuesta)
    wa = WhatsAppClient(token="TOKEN", phone_id="1234567890")
    wa._http = http
    return wa, http


async def test_envia_el_texto_al_endpoint_de_la_cloud_api():
    wa, http = _cliente_con_http()

    await wa.send_text("51987654321", "Te leo, cuentame mas.")

    url = http.post.call_args.args[0]
    assert "1234567890/messages" in url

    cuerpo = http.post.call_args.kwargs["json"]
    assert cuerpo["messaging_product"] == "whatsapp"
    assert cuerpo["to"] == "51987654321"
    assert cuerpo["type"] == "text"
    assert cuerpo["text"]["body"] == "Te leo, cuentame mas."


async def test_manda_el_token_en_la_cabecera_de_autorizacion():
    wa, http = _cliente_con_http()

    await wa.send_text("51987654321", "hola")

    cabeceras = http.post.call_args.kwargs["headers"]
    assert cabeceras["Authorization"] == "Bearer TOKEN"


async def test_si_meta_responde_con_error_no_se_propaga_la_excepcion():
    """Un fallo al enviar no debe tumbar el proceso en segundo plano."""
    wa, _ = _cliente_con_http(respuesta_status=400)

    await wa.send_text("51987654321", "hola")


async def test_si_la_red_falla_tampoco_se_propaga():
    wa, http = _cliente_con_http()
    http.post = AsyncMock(side_effect=httpx.ConnectError("sin red"))

    await wa.send_text("51987654321", "hola")


@pytest.mark.parametrize("texto", ["", "   "])
async def test_no_gasta_una_llamada_en_un_texto_vacio(texto):
    wa, http = _cliente_con_http()

    await wa.send_text("51987654321", texto)

    http.post.assert_not_called()


async def test_avisa_si_el_envio_funciono():
    """Los recordatorios necesitan saberlo para no marcar como enviado lo que fallo."""
    wa, _ = _cliente_con_http(respuesta_status=200)
    assert await wa.send_text("51987654321", "hola") is True

    wa, _ = _cliente_con_http(respuesta_status=400)
    assert await wa.send_text("51987654321", "hola") is False

    wa, http = _cliente_con_http()
    http.post = AsyncMock(side_effect=httpx.ConnectError("sin red"))
    assert await wa.send_text("51987654321", "hola") is False
