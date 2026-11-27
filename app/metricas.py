"""Registro anonimizado de uso (HU-15, RF-0015).

Lo que la tesis necesita medir sale de aqui, y solo como conteos: cuantos
estudiantes, cuantos mensajes y con que emocion, cuanto se uso la agenda,
cuantas crisis. Nunca texto, ni ids, ni codigos de usuario.

Las semanas empiezan el lunes y se cuentan en la hora de Lima: un mensaje del
domingo a las 9 de la noche es del domingo, aunque en UTC ya sea lunes.
"""

from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.storage.models import (
    CrisisEvent,
    EstadoOnboarding,
    EstadoTarea,
    GoogleCredential,
    Message,
    Task,
    User,
)


def _contar(session: Session, consulta) -> int:
    return int(session.scalar(consulta) or 0)


def _lunes(momento: datetime, zona: ZoneInfo) -> date:
    # SQLite devuelve las fechas sin zona, pero se guardaron en UTC.
    local = (momento if momento.tzinfo else momento.replace(tzinfo=UTC)).astimezone(zona)
    dia = local.date()
    return dia - timedelta(days=dia.weekday())


def _usuarios(session: Session) -> dict[str, int]:
    por_estado = Counter(
        dict(
            session.execute(
                select(User.estado_onboarding, func.count()).group_by(User.estado_onboarding)
            ).all()
        )
    )
    total = sum(por_estado.values())
    aceptaron = por_estado[EstadoOnboarding.ACEPTADO]
    rechazaron = por_estado[EstadoOnboarding.RECHAZADO]
    return {
        "total": total,
        "aceptaron": aceptaron,
        "rechazaron": rechazaron,
        "sin_terminar_onboarding": total - aceptaron - rechazaron,
    }


def _mensajes(session: Session) -> dict:
    filas = session.execute(
        select(Message.emocion, func.count()).where(Message.rol == "user").group_by(Message.emocion)
    ).all()
    por_emocion = {emocion: n for emocion, n in filas if emocion}
    return {"de_estudiantes": sum(n for _, n in filas), "por_emocion": por_emocion}


def _agenda(session: Session) -> dict[str, int]:
    por_estado = Counter(
        dict(session.execute(select(Task.estado, func.count()).group_by(Task.estado)).all())
    )
    return {
        "propuestas": sum(por_estado.values()),
        "confirmadas": por_estado[EstadoTarea.CONFIRMADA],
        "descartadas": por_estado[EstadoTarea.DESCARTADA],
        "canceladas": por_estado[EstadoTarea.CANCELADA],
        "pendientes": por_estado[EstadoTarea.PROPUESTA],
        "recordatorios_enviados": _contar(
            session,
            select(func.count()).select_from(Task).where(Task.recordatorio_enviado_at.is_not(None)),
        ),
        "vincularon_google": _contar(session, select(func.count()).select_from(GoogleCredential)),
    }


def _crisis(session: Session) -> dict:
    filas = session.execute(
        select(CrisisEvent.tipo_senal, func.count()).group_by(CrisisEvent.tipo_senal)
    ).all()
    return {
        "total": sum(n for _, n in filas),
        "estudiantes_distintos": _contar(
            session, select(func.count(func.distinct(CrisisEvent.user_id)))
        ),
        "por_tipo": {tipo: n for tipo, n in filas},
    }


def _por_semana(session: Session, zona: ZoneInfo) -> list[dict]:
    semanas: dict[date, dict] = defaultdict(
        lambda: {"mensajes": 0, "activos": set(), "propuestas_agenda": 0, "crisis": 0}
    )
    for user_id, creado in session.execute(
        select(Message.user_id, Message.created_at).where(Message.rol == "user")
    ):
        semana = semanas[_lunes(creado, zona)]
        semana["mensajes"] += 1
        semana["activos"].add(user_id)
    for (creado,) in session.execute(select(Task.created_at)):
        semanas[_lunes(creado, zona)]["propuestas_agenda"] += 1
    for (creado,) in session.execute(select(CrisisEvent.created_at)):
        semanas[_lunes(creado, zona)]["crisis"] += 1

    return [
        {
            "semana": inicio.isoformat(),
            "mensajes": datos["mensajes"],
            "estudiantes_activos": len(datos["activos"]),
            "propuestas_agenda": datos["propuestas_agenda"],
            "crisis": datos["crisis"],
        }
        for inicio, datos in sorted(semanas.items())
    ]


def resumen(session: Session, zona_horaria: str = "America/Lima") -> dict:
    return {
        "usuarios": _usuarios(session),
        "mensajes": _mensajes(session),
        "agenda": _agenda(session),
        "crisis": _crisis(session),
        "por_semana": _por_semana(session, ZoneInfo(zona_horaria)),
    }


def a_csv(datos: dict) -> str:
    """El resumen como CSV para Excel: separado por punto y coma (Excel en
    espanol) y con BOM, para que las tildes se vean bien al abrirlo."""
    filas = [["semana_desde", "mensajes", "estudiantes_activos", "propuestas_agenda", "crisis"]]
    filas += [
        [s["semana"], s["mensajes"], s["estudiantes_activos"], s["propuestas_agenda"], s["crisis"]]
        for s in datos["por_semana"]
    ]
    filas.append([])
    filas.append(["indicador", "valor"])
    for grupo in ("usuarios", "agenda"):
        filas += [[f"{grupo}.{k}", v] for k, v in datos[grupo].items()]
    filas.append(["mensajes.de_estudiantes", datos["mensajes"]["de_estudiantes"]])
    filas += [
        [f"mensajes.emocion.{k}", v] for k, v in sorted(datos["mensajes"]["por_emocion"].items())
    ]
    filas.append(["crisis.total", datos["crisis"]["total"]])
    filas.append(["crisis.estudiantes_distintos", datos["crisis"]["estudiantes_distintos"]])
    filas += [[f"crisis.tipo.{k}", v] for k, v in sorted(datos["crisis"]["por_tipo"].items())]
    return "\ufeff" + "\r\n".join(";".join(str(c) for c in fila) for fila in filas) + "\r\n"
