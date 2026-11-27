"""Textos del modulo de tareas. Español peruano, cercano y sin tecnicismos."""

from datetime import date, datetime, time, timedelta

_DIAS = ("lun.", "mar.", "mié.", "jue.", "vie.", "sáb.", "dom.")
_MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "set", "oct", "nov", "dic")

REGISTRADA = "Listo, quedó en tu Google Calendar ✅"

DESCARTADA = "Listo, no lo guardé. Si cambia algo, me avisas."

FALTA_FECHA = (
    "Me falta la fecha para agendarlo 🤔 ¿Me lo cuentas de nuevo con el día? "
    "Por ejemplo: «examen de cálculo el viernes a las 10»."
)

ERROR_CALENDARIO = (
    "No pude conectarme con Google Calendar 😕 Tu tarea sigue aquí: "
    "respóndeme *sí* en un ratito y lo intento otra vez."
)

_PEDIR_PERMISO = "Para guardar tus tareas necesito permiso para usar tu Google Calendar."
_PERMISO_PERDIDO = "Ya no tengo permiso para usar tu Google Calendar, hay que darlo de nuevo."


def resumen(titulo: str, fecha: date, hora: time | None, hora_fin: time | None = None) -> str:
    dia = f"{_DIAS[fecha.weekday()]} {fecha.day} {_MESES[fecha.month - 1]}"
    if hora is None:
        cuando = "todo el día"
    else:
        fin = hora_fin or (datetime.combine(fecha, hora) + timedelta(hours=1)).time()
        cuando = f"{hora:%H:%M} a {fin:%H:%M}"
    return f"*{titulo}*\n{dia} · {cuando}"


def propuesta(titulo: str, fecha: date, hora: time | None, hora_fin: time | None = None) -> str:
    return (
        f"¿Lo agendo así?\n{resumen(titulo, fecha, hora, hora_fin)}\n\n"
        "Respóndeme *sí* para guardarlo, *no* para descartarlo, o dime qué corregir."
    )


def enlace(
    url: str,
    titulo: str,
    fecha: date,
    hora: time | None,
    hora_fin: time | None = None,
    *,
    perdido: bool = False,
) -> str:
    return (
        f"{_PERMISO_PERDIDO if perdido else _PEDIR_PERMISO} Toca el enlace:\n"
        f"{url}\n\n"
        "Cuando termines, vuelve aquí y respóndeme *sí* para agendar:\n"
        f"{resumen(titulo, fecha, hora, hora_fin)}"
    )


# --- Modificar y cancelar (HU-11, HU-12) ---------------------------------------

MODIFICADA = "Listo, ya lo cambié en tu Google Calendar ✅"

CANCELADA = "Listo, lo quité de tu Google Calendar 🗑️"

CAMBIO_DESCARTADO = "Ok, lo dejé como estaba 👍"

FALTA_CAMBIO = "¿A qué día u hora lo cambio? 🤔 Por ejemplo: «pásalo al viernes a las 5»."

_AGENDA_VACIA = "No tienes compromisos agendados por ahora 📅"


def propuesta_modificacion(
    antes: tuple[str, date, time | None, time | None],
    despues: tuple[str, date, time | None, time | None],
) -> str:
    return (
        "¿Lo cambio así?\n"
        f"Antes: {resumen(*antes)}\n"
        f"Ahora: {resumen(*despues)}\n\n"
        "Respóndeme *sí* para cambiarlo o *no* para dejarlo como estaba."
    )


def propuesta_cancelacion(
    titulo: str, fecha: date, hora: time | None, hora_fin: time | None
) -> str:
    return (
        f"¿Lo quito de tu Google Calendar?\n{resumen(titulo, fecha, hora, hora_fin)}\n\n"
        "Respóndeme *sí* para borrarlo o *no* para dejarlo."
    )


def no_encontrada(agenda: list[tuple[str, date, time | None, time | None]]) -> str:
    if not agenda:
        return _AGENDA_VACIA
    lineas = "\n".join(f"• {resumen(*item).replace(chr(10), ' · ')}" for item in agenda[:8])
    return (
        "No encontré ese compromiso en tu agenda 🤔 Esto es lo que tienes:\n"
        f"{lineas}\n\n"
        "Dime cuál quieres cambiar o cancelar."
    )


# --- Recordatorios (HU-13) ------------------------------------------------------


def recordatorio(
    titulo: str, fecha: date, hora: time | None, hora_fin: time | None, ahora: datetime
) -> str:
    if hora is None:
        return f"📌 Hoy tienes: *{titulo}*. ¡Tú puedes! 💪"
    faltan = int((datetime.combine(fecha, hora) - ahora).total_seconds() // 60)
    cuando = "hoy" if fecha == ahora.date() else "mañana"
    rango = f"{hora:%H:%M} a {hora_fin:%H:%M}" if hora_fin else f"{hora:%H:%M}"
    return f"⏰ En {faltan} min: *{titulo}*\n{cuando.capitalize()} · {rango}\n\n¡Éxitos! 💪"
