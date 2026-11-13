"""Simulador de conversacion en la terminal.

Sirve para probar el chatbot sin WhatsApp ni ngrok: usa el LLM real y la base
SQLite local, y pasa por exactamente el mismo router que usara el webhook. Es
la forma rapida de leer conversaciones de verdad y ajustar los prompts.

    python -m app.cli

Comandos dentro del chat:
    /reset   borra tu usuario y vuelve a empezar desde el onboarding
    /salir   termina
"""

import asyncio
import sys

from sqlalchemy import delete

from app.config import get_settings
from app.deps import make_calendar
from app.llm.factory import make_llm
from app.privacy import hash_wa_number
from app.router import procesar_mensaje
from app.storage.db import make_engine, make_session_factory
from app.storage.models import CrisisEvent, GoogleCredential, Message, Task, User

NUMERO_POR_DEFECTO = "51999999999"


def _preparar_consola() -> None:
    """La consola de Windows no siempre viene en UTF-8 y los emojis revientan."""
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):  # pragma: no cover
            pass


def _borrar_usuario(factory, wa_hash: str) -> None:
    with factory() as session:
        user = session.query(User).filter(User.wa_hash == wa_hash).one_or_none()
        if user is None:
            return
        session.execute(delete(Message).where(Message.user_id == user.id))
        session.execute(delete(CrisisEvent).where(CrisisEvent.user_id == user.id))
        session.execute(delete(Task).where(Task.user_id == user.id))
        session.execute(delete(GoogleCredential).where(GoogleCredential.user_id == user.id))
        session.delete(user)
        session.commit()


def _diagnostico(respuesta) -> str:
    partes = []
    if respuesta.onboarding:
        partes.append("onboarding")
    if respuesta.hubo_crisis:
        partes.append("CRISIS")
    if respuesta.fuera_de_alcance:
        partes.append("fuera de alcance")
    if respuesta.es_tarea:
        partes.append("tarea")
    if respuesta.emocion:
        partes.append(respuesta.emocion)
    return " | ".join(partes) if partes else "-"


async def main() -> None:  # pragma: no cover - es un programa interactivo
    _preparar_consola()
    settings = get_settings()

    if not settings.llm_api_key:
        print("Falta LLM_API_KEY. Copia .env.example a .env y pon tu clave de DeepSeek.")
        return

    engine = make_engine(settings.database_url)
    factory = make_session_factory(engine)
    llm = make_llm(settings)
    calendar = make_calendar(settings)

    numero = input(f"Número de WhatsApp simulado [{NUMERO_POR_DEFECTO}]: ").strip()
    numero = numero or NUMERO_POR_DEFECTO
    wa_hash = hash_wa_number(numero)

    print()
    print(f"Modelo: {settings.llm_model} ({settings.llm_base_url})")
    print(f"Base:   {settings.database_url}")
    if calendar is None:
        print("Calendario: sin configurar (faltan las variables GOOGLE_* en el .env)")
    else:
        print("Calendario: Google Calendar. Para vincular, deja corriendo en otra terminal:")
        print("            uvicorn app.main:app")
    print("Comandos: /reset para empezar de cero, /salir para terminar.")
    print("-" * 60)

    while True:
        try:
            texto = input("\ntú> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nHasta luego.")
            break

        if texto.lower() in {"/salir", "/exit", "/quit", "salir"}:
            print("Hasta luego.")
            break

        if texto.lower() == "/reset":
            _borrar_usuario(factory, wa_hash)
            print("Listo, usuario borrado. El siguiente mensaje arranca el onboarding.")
            continue

        with factory() as session:
            respuesta = await procesar_mensaje(
                session, wa_hash, texto, llm, settings, calendar=calendar
            )

        print(f"\nbot> {respuesta.texto}")
        print(f"     [{_diagnostico(respuesta)}]")

    engine.dispose()


if __name__ == "__main__":  # pragma: no cover
    asyncio.run(main())
