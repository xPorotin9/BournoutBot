"""Fase 2 - historial y consentimientos (HU-02, HU-03, PU-08)."""

from app.storage import repo
from app.storage.models import EstadoOnboarding


def test_get_or_create_user_crea_una_sola_vez(session):
    u1 = repo.get_or_create_user(session, "hash-abc")
    u2 = repo.get_or_create_user(session, "hash-abc")

    assert u1.id == u2.id
    assert u1.estado_onboarding == EstadoOnboarding.NUEVO
    assert u1.consentimiento_at is None


def test_usuarios_distintos_son_registros_distintos(session):
    a = repo.get_or_create_user(session, "hash-a")
    b = repo.get_or_create_user(session, "hash-b")

    assert a.id != b.id


def test_save_message_guarda_rol_texto_y_emocion(session):
    u = repo.get_or_create_user(session, "hash-abc")

    repo.save_message(session, u.id, "user", "tengo tres examenes", emocion="estres")

    historial = repo.get_recent_history(session, u.id, 10)
    assert len(historial) == 1
    assert historial[0].rol == "user"
    assert historial[0].texto == "tengo tres examenes"
    assert historial[0].emocion == "estres"
    assert historial[0].created_at is not None


def test_get_recent_history_devuelve_los_ultimos_n_en_orden_cronologico(session):
    """PU-14: si el historial supera el limite, solo van los ultimos N."""
    u = repo.get_or_create_user(session, "hash-abc")
    for i in range(10):
        repo.save_message(session, u.id, "user", f"mensaje {i}")

    ultimos = repo.get_recent_history(session, u.id, 3)

    assert [m.texto for m in ultimos] == ["mensaje 7", "mensaje 8", "mensaje 9"]


def test_el_historial_no_mezcla_usuarios(session):
    a = repo.get_or_create_user(session, "hash-a")
    b = repo.get_or_create_user(session, "hash-b")
    repo.save_message(session, a.id, "user", "soy a")
    repo.save_message(session, b.id, "user", "soy b")

    assert [m.texto for m in repo.get_recent_history(session, a.id, 10)] == ["soy a"]


def test_registrar_consentimiento_guarda_fecha_y_hora(session):
    """PU-03."""
    u = repo.get_or_create_user(session, "hash-abc")

    repo.registrar_consentimiento(session, u.id)

    u = repo.get_or_create_user(session, "hash-abc")
    assert u.estado_onboarding == EstadoOnboarding.ACEPTADO
    assert u.consentimiento_at is not None


def test_save_crisis_event_no_guarda_el_texto_del_mensaje(session):
    """PU-08 y RNF-0003: del evento de crisis se guarda quien y cuando, nunca que dijo."""
    u = repo.get_or_create_user(session, "hash-abc")

    repo.save_crisis_event(session, u.id, tipo_senal="filtro_local")

    eventos = repo.get_crisis_events(session, u.id)
    assert len(eventos) == 1
    assert eventos[0].tipo_senal == "filtro_local"
    assert eventos[0].created_at is not None
    columnas = {c.name for c in eventos[0].__table__.columns}
    assert "texto" not in columnas
    assert "mensaje" not in columnas
