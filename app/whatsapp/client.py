"""Envio de mensajes por la WhatsApp Cloud API.

Un fallo al enviar no lanza excepciones: este cliente se usa desde una tarea en
segundo plano, donde una excepcion no llegaria a ningun lado y solo dejaria el
proceso a medias. Se registra en el log y se sigue.

Nota sobre los logs: nunca se escribe el numero de la persona (RNF-0003).
"""

import logging

import httpx

logger = logging.getLogger(__name__)

API_VERSION = "v21.0"


class WhatsAppClient:
    def __init__(
        self,
        token: str,
        phone_id: str,
        api_version: str = API_VERSION,
        timeout: float = 10.0,
    ) -> None:
        self._token = token
        self._phone_id = phone_id
        self._timeout = timeout
        self._url = f"https://graph.facebook.com/{api_version}/{phone_id}/messages"
        self._http: httpx.AsyncClient | None = None

    @property
    def http(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(timeout=self._timeout)
        return self._http

    async def send_text(self, to: str, texto: str) -> bool:
        """True si Meta acepto el mensaje. Nunca lanza excepciones."""
        if not texto or not texto.strip():
            return False

        try:
            respuesta = await self.http.post(
                self._url,
                headers={
                    "Authorization": f"Bearer {self._token}",
                    "Content-Type": "application/json",
                },
                json={
                    "messaging_product": "whatsapp",
                    "recipient_type": "individual",
                    "to": to,
                    "type": "text",
                    "text": {"preview_url": False, "body": texto},
                },
            )
        except httpx.HTTPError as exc:
            logger.warning("no se pudo enviar el mensaje por WhatsApp: %s", exc)
            return False

        if respuesta.status_code >= 400:
            logger.warning(
                "WhatsApp rechazo el envio (%s): %s", respuesta.status_code, respuesta.text
            )
            return False
        return True

    async def aclose(self) -> None:
        if self._http is not None:
            await self._http.aclose()
            self._http = None
