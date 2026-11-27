"""Sprint 3 - guardar cambios pendientes de una tarea agendada (HU-11, HU-12)
y lo que necesitan los recordatorios (HU-13)."""

from datetime import UTC, date, datetime, time, timedelta

from app.storage import repo
from app.storage.models import EstadoTarea, Task

HOY = date(2026, 11, 27)


def _confirmada(session, user_id, titulo, fecha, hora=None, evento="ev"):
    t = repo.save_propuesta(session, user_id, titulo=titulo, fecha=fecha, hora=hora)
    repo.confirmar_tarea(session, t.id, google_event_id=evento)
    return t


def test_la_agenda_son_las_tareas_confirmadas_desde_hoy_en_orden(session):
    u = repo.get_or_create_user(session, "h1")
    pasada = _confirmada(session, u.id, "Pasada", HOY - timedelta(days=1))
    tarde = _confirmada(session, u.id, "Tarde", HOY, time(16, 0))
    temprano = _confirmada(session, u.id, "Temprano", HOY, time(8, 0))
    repo.save_propuesta(session, u.id, titulo="Solo propuesta", fecha=HOY)

    agenda = repo.tareas_agendadas(session, u.id, desde=HOY)

    assert [t.titulo for t in agenda] == ["Temprano", "Tarde"]
    assert pasada.id not in [t.id for t in agenda]
    assert temprano.id == agenda[0].id and tarde.id == agenda[1].id


def test_la_agenda_no_mezcla_usuarios(session):
    a = repo.get_or_create_user(session, "ha")
    b = repo.get_or_create_user(session, "hb")
    _confirmada(session, a.id, "De A", HOY)

    assert repo.tareas_agendadas(session, b.id, desde=HOY) == []


def test_un_cambio_pendiente_guarda_que_se_quiere_hacer(session):
    u = repo.get_or_create_user(session, "h2")
    t = _confirmada(session, u.id, "Parcial", HOY, time(8, 0))

    repo.save_cambio(session, u.id, t.id, "modificar", fecha=HOY, hora=time(17, 0))

    cambio = repo.get_cambio_vigente(session, u.id, minutos=30)
    assert cambio.task_id == t.id
    assert cambio.accion == "modificar"
    assert cambio.hora == time(17, 0)


def test_solo_hay_un_cambio_pendiente_por_usuario(session):
    u = repo.get_or_create_user(session, "h3")
    t = _confirmada(session, u.id, "Parcial", HOY)
    repo.save_cambio(session, u.id, t.id, "cancelar")
    repo.save_cambio(session, u.id, t.id, "modificar", hora=time(9, 0))

    assert repo.get_cambio_vigente(session, u.id, minutos=30).accion == "modificar"


def test_un_cambio_viejo_ya_no_esta_vigente(session):
    u = repo.get_or_create_user(session, "h4")
    t = _confirmada(session, u.id, "Parcial", HOY)
    cambio = repo.save_cambio(session, u.id, t.id, "cancelar")
    cambio.created_at = datetime.now(UTC) - timedelta(hours=2)
    session.commit()

    assert repo.get_cambio_vigente(session, u.id, minutos=30) is None


def test_descartar_un_cambio_lo_quita(session):
    u = repo.get_or_create_user(session, "h5")
    t = _confirmada(session, u.id, "Parcial", HOY)
    repo.save_cambio(session, u.id, t.id, "cancelar")

    repo.descartar_cambios(session, u.id)

    assert repo.get_cambio_vigente(session, u.id, minutos=30) is None


def test_aplicar_una_modificacion_cambia_solo_lo_pedido(session):
    u = repo.get_or_create_user(session, "h6")
    t = _confirmada(session, u.id, "Parcial", HOY, time(8, 0))
    t.recordatorio_enviado_at = datetime.now(UTC)
    session.commit()

    repo.modificar_tarea(session, t.id, fecha=HOY + timedelta(days=1), hora=time(17, 0))

    session.refresh(t)
    assert t.titulo == "Parcial"
    assert t.fecha == HOY + timedelta(days=1)
    assert t.hora == time(17, 0)
    # Con la nueva hora hay que volver a recordarla.
    assert t.recordatorio_enviado_at is None


def test_cancelar_deja_la_tarea_cancelada(session):
    u = repo.get_or_create_user(session, "h7")
    t = _confirmada(session, u.id, "Parcial", HOY)

    repo.cancelar_tarea(session, t.id)

    assert session.get(Task, t.id).estado == EstadoTarea.CANCELADA
    assert repo.tareas_agendadas(session, u.id, desde=HOY) == []


def test_el_numero_cifrado_se_guarda_una_sola_vez(session):
    u = repo.get_or_create_user(session, "h8")

    repo.guardar_numero_cifrado(session, u.id, "cifrado-1")
    repo.guardar_numero_cifrado(session, u.id, "cifrado-2")

    session.refresh(u)
    assert u.wa_cifrado == "cifrado-1"


def test_marcar_recordatorio_enviado(session):
    u = repo.get_or_create_user(session, "h9")
    t = _confirmada(session, u.id, "Parcial", HOY, time(8, 0))

    repo.marcar_recordatorio(session, t.id)

    assert session.get(Task, t.id).recordatorio_enviado_at is not None
