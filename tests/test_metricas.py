"""Sprint 4 - registro anonimizado de uso (HU-15, RF-0015).

Para la tesis solo se usan conteos: nunca texto, ni ids, ni codigos de usuario.
"""

import json
from datetime import UTC, date, datetime, time

from app import metricas
from app.storage import repo
from app.storage.models import EstadoOnboarding, Message, Task


def _poblar(session):
    a = repo.get_or_create_user(session, "codigo-secreto-a")
    repo.registrar_consentimiento(session, a.id)
    b = repo.get_or_create_user(session, "codigo-secreto-b")
    repo.registrar_consentimiento(session, b.id)
    c = repo.get_or_create_user(session, "codigo-secreto-c")
    repo.set_estado_onboarding(session, c.id, EstadoOnboarding.RECHAZADO)
    repo.get_or_create_user(session, "codigo-secreto-d")  # sin terminar

    repo.save_message(session, a.id, "user", "texto privado de A", emocion="estres")
    repo.save_message(session, a.id, "assistant", "respuesta del bot")
    repo.save_message(session, b.id, "user", "texto privado de B", emocion="estres")
    repo.save_message(session, b.id, "user", "otro texto privado", emocion="positivo")

    repo.save_crisis_event(session, a.id, tipo_senal="filtro_local")
    repo.save_google_token(session, a.id, "cifrado")

    t1 = repo.save_propuesta(session, a.id, titulo="Parcial secreto", fecha=date(2026, 12, 1))
    repo.confirmar_tarea(session, t1.id, google_event_id="ev-1")
    repo.marcar_recordatorio(session, t1.id)
    t2 = repo.save_propuesta(session, a.id, titulo="Otra", fecha=date(2026, 12, 2))
    repo.confirmar_tarea(session, t2.id, google_event_id="ev-2")
    repo.cancelar_tarea(session, t2.id)
    repo.save_propuesta(session, b.id, titulo="Descartada luego", fecha=date(2026, 12, 3))
    repo.save_propuesta(session, b.id, titulo="Pendiente", fecha=date(2026, 12, 4))
    return a, b


def test_cuenta_usuarios_por_estado_del_consentimiento(session):
    _poblar(session)

    r = metricas.resumen(session)

    assert r["usuarios"] == {
        "total": 4,
        "aceptaron": 2,
        "rechazaron": 1,
        "sin_terminar_onboarding": 1,
    }


def test_cuenta_solo_los_mensajes_de_los_estudiantes_y_sus_emociones(session):
    _poblar(session)

    r = metricas.resumen(session)

    assert r["mensajes"]["de_estudiantes"] == 3
    assert r["mensajes"]["por_emocion"] == {"estres": 2, "positivo": 1}


def test_cuenta_el_uso_de_la_agenda(session):
    _poblar(session)

    agenda = metricas.resumen(session)["agenda"]

    assert agenda["propuestas"] == 4
    assert agenda["confirmadas"] == 1
    assert agenda["canceladas"] == 1
    assert agenda["descartadas"] == 1
    assert agenda["pendientes"] == 1
    assert agenda["recordatorios_enviados"] == 1
    assert agenda["vincularon_google"] == 1


def test_cuenta_las_crisis_sin_decir_de_quien(session):
    _poblar(session)

    crisis = metricas.resumen(session)["crisis"]

    assert crisis == {"total": 1, "estudiantes_distintos": 1, "por_tipo": {"filtro_local": 1}}


def test_agrupa_por_semana_desde_el_lunes(session):
    a, _ = _poblar(session)
    for m in session.query(Message).all():
        m.created_at = datetime(2026, 11, 10, 15, 0, tzinfo=UTC)  # martes
    session.query(Message).filter(
        Message.texto == "otro texto privado"
    ).one().created_at = datetime(2026, 11, 17, 15, 0, tzinfo=UTC)
    for t in session.query(Task).all():
        t.created_at = datetime(2026, 11, 11, 15, 0, tzinfo=UTC)
    session.commit()

    semanas = metricas.resumen(session)["por_semana"]
    por_inicio = {s["semana"]: s for s in semanas}

    assert por_inicio["2026-11-09"]["mensajes"] == 2
    assert por_inicio["2026-11-09"]["estudiantes_activos"] == 2
    assert por_inicio["2026-11-09"]["propuestas_agenda"] == 4
    assert por_inicio["2026-11-16"]["mensajes"] == 1


def test_la_semana_se_cuenta_en_hora_de_lima(session):
    """Un mensaje del domingo a las 9 pm en Lima es lunes en UTC."""
    a = repo.get_or_create_user(session, "h")
    repo.registrar_consentimiento(session, a.id)
    m = repo.save_message(session, a.id, "user", "hola", emocion="neutro")
    m.created_at = datetime(2026, 11, 16, 2, 0, tzinfo=UTC)  # dom 15 nov 21:00 en Lima
    session.commit()

    semanas = metricas.resumen(session, zona_horaria="America/Lima")["por_semana"]

    assert [s["semana"] for s in semanas] == ["2026-11-09"]


def test_no_aparece_ningun_texto_ni_codigo_de_usuario(session):
    _poblar(session)

    crudo = json.dumps(metricas.resumen(session), ensure_ascii=False)

    for privado in (
        "texto privado",
        "codigo-secreto",
        "Parcial secreto",
        "respuesta del bot",
        "ev-1",
    ):
        assert privado not in crudo


def test_una_base_vacia_no_rompe_nada(session):
    r = metricas.resumen(session)

    assert r["usuarios"]["total"] == 0
    assert r["por_semana"] == []


def test_una_hora_sin_valor_no_afecta(session):
    a = repo.get_or_create_user(session, "h2")
    repo.save_propuesta(session, a.id, titulo="x", fecha=date(2026, 12, 1), hora=time(9, 0))

    assert metricas.resumen(session)["agenda"]["propuestas"] == 1
