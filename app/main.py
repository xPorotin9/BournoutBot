"""Webhook de WhatsApp (HU-01, RF-0001).

    GET  /webhook   verificacion que hace Meta al configurar la URL
    POST /webhook   mensajes entrantes

Registro anonimizado de uso (HU-15), solo conteos:

    GET  /estadisticas            usuarios, mensajes, agenda y crisis por semana

Recordatorios (HU-13), llamado por cron-job.org cada 10 minutos:

    GET  /recordatorios           avisa de lo que empieza en la proxima hora

Vinculacion con Google Calendar (HU-10):

    GET  /oauth/google/start      el enlace que el bot manda por WhatsApp
    GET  /oauth/google/callback   a donde Google devuelve a la persona

Politica de privacidad publica, que Meta exige para publicar la app:

    GET  /privacidad

El POST contesta 200 de inmediato y deja el trabajo pesado -LLM y base de
datos- en una tarea en segundo plano. Meta espera la respuesta pocos segundos
y reintenta si no la recibe; generar una respuesta empatica toma mas que eso.

    uvicorn app.main:app --reload
    ngrok http 8000
"""

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import BackgroundTasks, Depends, FastAPI, Query, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from sqlalchemy.orm import Session, sessionmaker

from app import deps, metricas
from app.calendar import seguridad
from app.calendar.base import CalendarError, CalendarProvider
from app.config import Settings
from app.emotional.prompts import RESPUESTA_DE_RESPALDO
from app.fallback import NO_ES_TEXTO
from app.llm.base import LLMProvider
from app.politica import pagina as pagina_de_privacidad
from app.privacy import hash_wa_number
from app.router import procesar_mensaje
from app.storage import repo
from app.storage.models import EstadoOnboarding
from app.tasks import recordatorios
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
CalendarDep = Annotated[CalendarProvider | None, Depends(deps.get_calendar)]


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.mensajes_vistos = MemoriaDeMensajes()
    yield


app = FastAPI(title="Chatbot de apoyo emocional y organizacion de tareas", lifespan=lifespan)


@app.get("/salud")
async def salud() -> dict[str, str]:
    return {"estado": "ok"}


@app.get("/privacidad", response_class=HTMLResponse)
async def privacidad(settings: SettingsDep) -> str:
    """Politica de privacidad publica. Meta la exige para publicar la app."""
    return pagina_de_privacidad(settings.contacto_investigador)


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
    calendar: CalendarDep,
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
        tareas.add_task(atender, mensaje, factory, llm, settings, wa, calendar)

    return {"estado": "ok"}


async def atender(
    mensaje: MensajeEntrante,
    factory: sessionmaker[Session],
    llm: LLMProvider,
    settings: Settings,
    wa: WhatsAppClient,
    calendar: CalendarProvider | None = None,
) -> None:
    """Procesa un mensaje y responde. Corre fuera del ciclo del webhook."""
    if mensaje.tipo != "text" or not (mensaje.texto or "").strip():
        await wa.send_text(mensaje.wa_id, NO_ES_TEXTO)
        return

    wa_hash = hash_wa_number(mensaje.wa_id, settings.privacy_salt)

    try:
        with factory() as session:
            respuesta = await procesar_mensaje(
                session, wa_hash, mensaje.texto, llm, settings, calendar=calendar
            )
            _guardar_numero_si_acepto(session, wa_hash, mensaje.wa_id, settings)
    except Exception:
        # En el log va el hash recortado, nunca el numero (RNF-0003).
        logger.exception("fallo al atender el mensaje del usuario %s", wa_hash[:8])
        await wa.send_text(mensaje.wa_id, RESPUESTA_DE_RESPALDO)
        return

    await wa.send_text(mensaje.wa_id, respuesta.texto)


def _guardar_numero_si_acepto(
    session: Session, wa_hash: str, numero: str, settings: Settings
) -> None:
    """Para poder escribirle primero (HU-13). Solo con consentimiento y cifrado."""
    user = repo.get_or_create_user(session, wa_hash)
    if user.estado_onboarding == EstadoOnboarding.ACEPTADO and user.wa_cifrado is None:
        repo.guardar_numero_cifrado(
            session, user.id, seguridad.cifrar(numero, settings.token_secret)
        )


# --- Registro anonimizado de uso (HU-15) -------------------------------------


@app.get("/estadisticas")
async def estadisticas(settings: SettingsDep, factory: FactoryDep, clave: str = ""):
    """Solo conteos para la tesis: nunca texto, ids ni codigos de usuario."""
    if settings.estadisticas_clave and clave != settings.estadisticas_clave:
        return PlainTextResponse("clave incorrecta", status_code=403)
    with factory() as session:
        return metricas.resumen(session, zona_horaria=settings.zona_horaria)


# --- Recordatorios (HU-13) ------------------------------------------------------


@app.get("/recordatorios")
async def enviar_recordatorios(
    settings: SettingsDep, factory: FactoryDep, wa: WhatsAppDep
) -> dict[str, int]:
    """Lo llama cron-job.org cada 10 minutos.

    No necesita clave: solo envia lo que ya corresponde y cada compromiso una
    sola vez, asi que llamarlo de mas no repite ni adelanta nada.
    """
    ahora = datetime.now(ZoneInfo(settings.zona_horaria)).replace(tzinfo=None)
    with factory() as session:
        enviados = await recordatorios.enviar_pendientes(session, wa, settings, ahora)
    if enviados:
        logger.info("recordatorios enviados: %s", enviados)
    return {"enviados": enviados}


# --- Vinculacion con Google Calendar ----------------------------------------


def _pagina(titulo: str, detalle: str, status_code: int = 200) -> HTMLResponse:
    html = (
        '<!doctype html><html lang="es"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{titulo}</title></head>"
        '<body style="font-family:system-ui,sans-serif;max-width:28rem;margin:18vh auto;'
        'padding:0 1.5rem;text-align:center;color:#222">'
        f'<h1 style="font-size:1.4rem">{titulo}</h1><p>{detalle}</p></body></html>'
    )
    return HTMLResponse(html, status_code=status_code)


_ENLACE_INVALIDO = (
    "Este enlace no es válido",
    "Vuelve a WhatsApp y pídele al asistente que te mande uno nuevo.",
)
_NO_VINCULADO = (
    "Tu calendario no se vinculó",
    "No pasa nada. Si quieres intentarlo otra vez, vuelve a WhatsApp y "
    "cuéntale al asistente tu tarea.",
)


@app.get("/oauth/google/start")
async def google_start(settings: SettingsDep, calendar: CalendarDep, state: str = ""):
    """El enlace corto que viaja por WhatsApp. Redirige a la pantalla de Google."""
    if calendar is None:
        return _pagina("Calendario no disponible", "Intenta más tarde.", status_code=503)
    if seguridad.leer_state(state, settings.token_secret) is None:
        return _pagina(*_ENLACE_INVALIDO, status_code=400)
    return RedirectResponse(calendar.auth_url(state), status_code=307)


@app.get("/oauth/google/callback")
async def google_callback(
    settings: SettingsDep,
    factory: FactoryDep,
    calendar: CalendarDep,
    state: str = "",
    code: str | None = None,
    error: str | None = None,
) -> HTMLResponse:
    if calendar is None:
        return _pagina("Calendario no disponible", "Intenta más tarde.", status_code=503)

    user_id = seguridad.leer_state(state, settings.token_secret)
    if user_id is None:
        return _pagina(*_ENLACE_INVALIDO, status_code=400)
    if error:
        # La persona toco "Cancelar" en la pantalla de Google.
        return _pagina(*_NO_VINCULADO)
    if not code:
        return _pagina(*_ENLACE_INVALIDO, status_code=400)

    try:
        refresh = await calendar.canjear_codigo(code)
    except CalendarError as exc:
        logger.warning("no se pudo canjear el codigo de Google del usuario %s: %s", user_id, exc)
        return _pagina(*_NO_VINCULADO)

    with factory() as session:
        repo.save_google_token(session, user_id, seguridad.cifrar(refresh, settings.token_secret))

    return _pagina(
        "¡Listo! Tu calendario quedó vinculado",
        "Ya puedes cerrar esta página y volver a WhatsApp. "
        "Respóndele <b>sí</b> al asistente para que agende tu tarea.",
    )
