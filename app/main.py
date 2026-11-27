"""Webhook de WhatsApp (HU-01, RF-0001).

    GET  /webhook   verificacion que hace Meta al configurar la URL
    POST /webhook   mensajes entrantes

Paginas web (inicio publico y panel del investigador con usuario y clave):

    GET  /                          que es el bot
    GET  /admin                     estadisticas de uso (HU-15), solo conteos
    POST /admin/login, /admin/salir
    GET  /admin/estadisticas.csv    y .json, para sacar resultados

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
from urllib.parse import parse_qs
from zoneinfo import ZoneInfo

from fastapi import BackgroundTasks, Depends, FastAPI, Query, Request
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)
from sqlalchemy.orm import Session, sessionmaker
from starlette.exceptions import HTTPException as StarletteHTTPException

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
from app.web import paginas, sesion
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
    app.state.intentos_admin = sesion.Limitador()
    yield


app = FastAPI(title="Chatbot de apoyo emocional y organizacion de tareas", lifespan=lifespan)


@app.exception_handler(StarletteHTTPException)
async def pagina_de_error(request: Request, exc: StarletteHTTPException):
    """Una direccion que no existe muestra al robot, no un JSON."""
    if exc.status_code == 404 and request.method == "GET":
        return HTMLResponse(paginas.no_encontrado(), status_code=404)
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


@app.get("/", response_class=HTMLResponse)
async def inicio(settings: SettingsDep) -> str:
    return paginas.inicio(settings.enlace_whatsapp, settings.contacto_psicologia_univ)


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
    if hub_mode is None:
        # Alguien la abrio en el navegador: se le explica en vez de un texto seco.
        return HTMLResponse(paginas.no_encontrado(), status_code=403)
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


# --- Panel del investigador: estadisticas de uso (HU-15) ------------------------


def _admin_actual(request: Request, settings: Settings) -> str | None:
    if not sesion.configurado(settings):
        return None
    return sesion.leer(request.cookies.get(sesion.COOKIE), settings.token_secret)


@app.get("/estadisticas")
async def estadisticas_antigua() -> RedirectResponse:
    """La direccion publica de antes: ahora el panel pide usuario y clave."""
    return RedirectResponse("/admin", status_code=307)


@app.get("/admin", response_class=HTMLResponse)
async def admin(request: Request, settings: SettingsDep, factory: FactoryDep) -> str:
    usuario = _admin_actual(request, settings)
    if usuario is None:
        return paginas.login()
    with factory() as session:
        datos = metricas.resumen(session, zona_horaria=settings.zona_horaria)
    return paginas.admin(datos, usuario)


@app.post("/admin/login")
async def admin_login(request: Request, settings: SettingsDep):
    campos = parse_qs((await request.body()).decode("utf-8", "replace"))
    usuario = campos.get("usuario", [""])[0].strip()
    clave = campos.get("clave", [""])[0]
    origen = request.client.host if request.client else "desconocido"
    limitador: sesion.Limitador = request.app.state.intentos_admin

    if not sesion.configurado(settings):
        return HTMLResponse(paginas.login("El panel todavía no está configurado."), status_code=503)
    if limitador.bloqueado(origen):
        return HTMLResponse(
            paginas.login("Demasiados intentos. Espera unos minutos.", usuario), status_code=429
        )
    if not sesion.credenciales_validas(usuario, clave, settings):
        limitador.fallo(origen)
        logger.warning("intento fallido de entrar al panel")
        return HTMLResponse(
            paginas.login("Usuario o contraseña incorrectos.", usuario), status_code=401
        )

    limitador.exito(origen)
    respuesta = RedirectResponse("/admin", status_code=303)
    respuesta.set_cookie(
        sesion.COOKIE,
        sesion.crear(usuario, settings.token_secret),
        max_age=sesion.DURACION_SEGUNDOS,
        httponly=True,
        samesite="lax",
        secure=settings.url_publica.startswith("https"),
        path="/",
    )
    return respuesta


@app.post("/admin/salir")
async def admin_salir() -> RedirectResponse:
    respuesta = RedirectResponse("/", status_code=303)
    respuesta.delete_cookie(sesion.COOKIE, path="/")
    return respuesta


@app.get("/admin/estadisticas.json")
async def estadisticas_json(request: Request, settings: SettingsDep, factory: FactoryDep):
    if _admin_actual(request, settings) is None:
        return JSONResponse({"detail": "inicia sesion en /admin"}, status_code=401)
    with factory() as session:
        return metricas.resumen(session, zona_horaria=settings.zona_horaria)


@app.get("/admin/estadisticas.csv")
async def estadisticas_csv(request: Request, settings: SettingsDep, factory: FactoryDep):
    if _admin_actual(request, settings) is None:
        return RedirectResponse("/admin", status_code=303)
    with factory() as session:
        datos = metricas.resumen(session, zona_horaria=settings.zona_horaria)
    return Response(
        metricas.a_csv(datos),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="bournoutbot-estadisticas.csv"'},
    )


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
    return HTMLResponse(paginas.aviso(titulo, detalle, pose="pensando"), status_code=status_code)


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

    return HTMLResponse(paginas.vinculado(settings.enlace_whatsapp))
