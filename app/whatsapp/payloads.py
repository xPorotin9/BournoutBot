"""Lectura del payload que manda la WhatsApp Cloud API.

Todo aqui es defensivo. El webhook es un endpoint publico al que Meta le manda
avisos de entrega, reacciones, mensajes de sistema y formatos que todavia no
existen. Cualquier cosa que no se entienda se ignora en silencio: lo peor que
puede pasar es devolver un error, porque Meta reintenta el mismo payload.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class MensajeEntrante:
    wa_id: str
    tipo: str
    texto: str | None
    message_id: str


def _texto_de(mensaje: dict) -> str | None:
    cuerpo = mensaje.get("text")
    if isinstance(cuerpo, dict):
        valor = cuerpo.get("body")
        if isinstance(valor, str):
            return valor
    return None


def extraer_mensajes(payload: object) -> list[MensajeEntrante]:
    if not isinstance(payload, dict):
        return []

    mensajes: list[MensajeEntrante] = []
    for entrada in payload.get("entry") or []:
        if not isinstance(entrada, dict):
            continue
        for cambio in entrada.get("changes") or []:
            if not isinstance(cambio, dict):
                continue
            valor = cambio.get("value")
            if not isinstance(valor, dict):
                continue
            # "statuses" son avisos de entrega o lectura, no mensajes.
            for bruto in valor.get("messages") or []:
                if not isinstance(bruto, dict):
                    continue
                tipo = bruto.get("type") or "desconocido"
                mensajes.append(
                    MensajeEntrante(
                        wa_id=str(bruto.get("from") or ""),
                        tipo=str(tipo),
                        texto=_texto_de(bruto) if tipo == "text" else None,
                        message_id=str(bruto.get("id") or ""),
                    )
                )
    return mensajes
