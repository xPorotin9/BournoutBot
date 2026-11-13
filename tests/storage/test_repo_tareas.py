"""Sprint 3 - persistencia de la vinculacion con Google y de las tareas."""

from datetime import UTC, date, datetime, time, timedelta

from app.storage import repo
from app.storage.models import EstadoTarea


def _usuario(session):
    return repo.get_or_create_user(session, "hash-de-prueba")


def test_un_usuario_nuevo_no_tiene_calendario_vinculado(session):
    u = _usuario(session)

    assert repo.get_google_token(session, u.id) is None


def test_se_guarda_el_token_cifrado_tal_cual_llega(session):
    u = _usuario(session)

    repo.save_google_token(session, u.id, "token-cifrado")

    assert repo.get_google_token(session, u.id) == "token-cifrado"


def test_volver_a_vincular_reemplaza_el_token_anterior(session):
    u = _usuario(session)
    repo.save_google_token(session, u.id, "viejo")

    repo.save_google_token(session, u.id, "nuevo")

    assert repo.get_google_token(session, u.id) == "nuevo"


def test_se_puede_quitar_la_vinculacion(session):
    u = _usuario(session)
    repo.save_google_token(session, u.id, "token")

    repo.delete_google_token(session, u.id)

    assert repo.get_google_token(session, u.id) is None


def test_una_propuesta_guarda_lo_que_se_entendio_y_queda_pendiente(session):
    u = _usuario(session)

    t = repo.save_propuesta(
        session, u.id, titulo="Examen", fecha=date(2026, 11, 20), hora=time(10, 0)
    )

    assert t.estado == EstadoTarea.PROPUESTA
    assert t.google_event_id is None
    assert repo.get_propuesta_vigente(session, u.id, minutos=30).id == t.id


def test_una_propuesta_nueva_descarta_la_anterior(session):
    u = _usuario(session)
    vieja = repo.save_propuesta(session, u.id, titulo="A", fecha=date(2026, 11, 20))

    nueva = repo.save_propuesta(session, u.id, titulo="B", fecha=date(2026, 11, 21))

    assert repo.get_propuesta_vigente(session, u.id, minutos=30).id == nueva.id
    assert session.get(type(vieja), vieja.id).estado == EstadoTarea.DESCARTADA


def test_una_propuesta_vieja_ya_no_esta_vigente(session):
    """CU-08 FA-02: si la persona no respondio a tiempo, no se registra nada."""
    u = _usuario(session)
    t = repo.save_propuesta(session, u.id, titulo="Examen", fecha=date(2026, 11, 20))
    t.created_at = datetime.now(UTC) - timedelta(minutes=45)
    session.commit()

    assert repo.get_propuesta_vigente(session, u.id, minutos=30) is None


def test_confirmar_guarda_el_id_del_evento(session):
    u = _usuario(session)
    t = repo.save_propuesta(session, u.id, titulo="Examen", fecha=date(2026, 11, 20))

    repo.confirmar_tarea(session, t.id, google_event_id="evento-1")

    assert t.estado == EstadoTarea.CONFIRMADA
    assert t.google_event_id == "evento-1"
    assert repo.get_propuesta_vigente(session, u.id, minutos=30) is None


def test_descartar_deja_al_usuario_sin_propuesta(session):
    u = _usuario(session)
    t = repo.save_propuesta(session, u.id, titulo="Examen", fecha=date(2026, 11, 20))

    repo.descartar_tarea(session, t.id)

    assert repo.get_propuesta_vigente(session, u.id, minutos=30) is None


def test_las_propuestas_de_un_usuario_no_se_mezclan_con_las_de_otro(session):
    a = repo.get_or_create_user(session, "hash-a")
    b = repo.get_or_create_user(session, "hash-b")
    repo.save_propuesta(session, a.id, titulo="De A", fecha=date(2026, 11, 20))

    assert repo.get_propuesta_vigente(session, b.id, minutos=30) is None
