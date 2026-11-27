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
