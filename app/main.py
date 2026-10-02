"""Webhook de WhatsApp (HU-01, RF-0001).

    GET  /webhook   verificacion que hace Meta al configurar la URL
    POST /webhook   mensajes entrantes

El POST contesta 200 de inmediato y deja el trabajo pesado -LLM y base de
datos- en una tarea en segundo plano. Meta espera la respuesta pocos segundos
y reintenta si no la recibe; generar una respuesta empatica toma mas que eso.

    uvicorn app.main:app --reload
    ngrok http 8000
"""

import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session, sessionmaker

from app import deps
from app.config import Settings
from app.emotional.prompts import RESPUESTA_DE_RESPALDO
from app.fallback import NO_ES_TEXTO
from app.llm.base import LLMProvider
from app.privacy import hash_wa_number
from app.router import procesar_mensaje
from app.whatsapp.client import WhatsAppClient
from app.whatsapp.dedup import MemoriaDeMensajes
from app.whatsapp.payloads import MensajeEntrante, extraer_mensajes

logger = logging.getLogger(__name__)

# Dependencias con nombre: mantienen las firmas de los endpoints legibles y
# siguen siendo reemplazables desde las pruebas con dependency_overrides.
SettingsDep = Annotated[Settings, Depends(deps.get_settings_dep)]
FactoryDep = Annotated["sessionmaker[Session]", Depends(deps.get_session_factory)]
LLMDep = Annotated[LLMProvider, Depends(deps.get_llm)]
WhatsAppDep = Annotated[WhatsAppClient, Depends(deps.get_whatsapp_client)]


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.mensajes_vistos = MemoriaDeMensajes()
    yield


app = FastAPI(title="Chatbot de apoyo emocional y organizacion de tareas", lifespan=lifespan)


@app.get("/salud")
async def salud() -> dict[str, str]:
    return {"estado": "ok"}


@app.get("/webhook")
async def verificar(
    settings: SettingsDep,
    hub_mode: Annotated[str | None, Query(alias="hub.mode")] = None,
    hub_verify_token: Annotated[str | None, Query(alias="hub.verify_token")] = None,
    hub_challenge: Annotated[str | None, Query(alias="hub.challenge")] = None,
) -> PlainTextResponse:
    """Meta llama aqui una vez, al guardar la URL del webhook."""
    if hub_mode == "subscribe" and hub_verify_token == settings.whatsapp_verify_token:
        return PlainTextResponse(hub_challenge or "")
    return PlainTextResponse("verificacion fallida", status_code=403)


@app.post("/webhook")
async def recibir(
    request: Request,
    tareas: BackgroundTasks,
    settings: SettingsDep,
    factory: FactoryDep,
    llm: LLMDep,
    wa: WhatsAppDep,
) -> dict[str, str]:
    try:
        payload = await request.json()
    except Exception:
        # Ni siquiera es JSON. Se ignora, pero se contesta 200.
        return {"estado": "ignorado"}

    memoria: MemoriaDeMensajes = request.app.state.mensajes_vistos

    for mensaje in extraer_mensajes(payload):
        if memoria.ya_visto(mensaje.message_id):
            logger.info("mensaje repetido, se ignora")
            continue
        tareas.add_task(atender, mensaje, factory, llm, settings, wa)

    return {"estado": "ok"}


async def atender(
    mensaje: MensajeEntrante,
    factory: sessionmaker[Session],
    llm: LLMProvider,
    settings: Settings,
    wa: WhatsAppClient,
) -> None:
    """Procesa un mensaje y responde. Corre fuera del ciclo del webhook."""
    if mensaje.tipo != "text" or not (mensaje.texto or "").strip():
        await wa.send_text(mensaje.wa_id, NO_ES_TEXTO)
        return

    wa_hash = hash_wa_number(mensaje.wa_id, settings.privacy_salt)

    try:
        with factory() as session:
            respuesta = await procesar_mensaje(session, wa_hash, mensaje.texto, llm, settings)
    except Exception:
        # En el log va el hash recortado, nunca el numero (RNF-0003).
        logger.exception("fallo al atender el mensaje del usuario %s", wa_hash[:8])
        await wa.send_text(mensaje.wa_id, RESPUESTA_DE_RESPALDO)
        return

    await wa.send_text(mensaje.wa_id, respuesta.texto)
