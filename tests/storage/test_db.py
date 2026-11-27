"""Bases creadas antes de que existiera una columna siguen funcionando."""

from sqlalchemy import create_engine, inspect, text

from app.storage import db
from app.storage.db import make_engine


def test_una_base_vieja_de_tareas_recibe_la_columna_hora_fin(tmp_path):
    url = f"sqlite:///{tmp_path / 'vieja.db'}"
    vieja = create_engine(url)
    with vieja.begin() as c:
        c.execute(
            text(
                "CREATE TABLE tasks (id INTEGER PRIMARY KEY, user_id INTEGER, titulo VARCHAR(120),"
                " descripcion TEXT, fecha DATE, hora TIME, estado VARCHAR(10),"
                " google_event_id VARCHAR(255), created_at DATETIME)"
            )
        )
    vieja.dispose()

    engine = make_engine(url)

    columnas = {c["name"] for c in inspect(engine).get_columns("tasks")}
    assert "hora_fin" in columnas
    engine.dispose()


def test_en_postgres_cada_tabla_queda_con_row_level_security():
    """Supabase publica las tablas por su API REST; con RLS activo y sin
    politicas, esa API no puede leer nada. El bot entra como duenio y no se
    ve afectado."""
    sentencias = db.sentencias_rls(["users", "messages"])

    assert sentencias == [
        "ALTER TABLE users ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE messages ENABLE ROW LEVEL SECURITY",
    ]


def test_el_rls_cubre_todas_las_tablas_del_modelo():
    from app.storage.models import Base

    tablas = set(Base.metadata.tables)

    assert {"users", "messages", "crisis_events", "google_credentials", "tasks"} <= tablas
    assert len(db.sentencias_rls(sorted(tablas))) == len(tablas)


def test_en_sqlite_no_se_intenta_activar_rls(tmp_path):
    # SQLite no tiene RLS: si se intentara, make_engine fallaria aqui.
    engine = make_engine(f"sqlite:///{tmp_path / 'nueva.db'}")
    engine.dispose()


def test_una_base_vieja_recibe_las_columnas_de_recordatorios(tmp_path):
    url = f"sqlite:///{tmp_path / 'vieja2.db'}"
    vieja = create_engine(url)
    with vieja.begin() as c:
        c.execute(
            text(
                "CREATE TABLE users (id INTEGER PRIMARY KEY, wa_hash VARCHAR(64),"
                " estado_onboarding VARCHAR(20), consentimiento_at DATETIME, created_at DATETIME)"
            )
        )
        c.execute(
            text(
                "CREATE TABLE tasks (id INTEGER PRIMARY KEY, user_id INTEGER, titulo VARCHAR(120),"
                " descripcion TEXT, fecha DATE, hora TIME, hora_fin TIME, estado VARCHAR(10),"
                " google_event_id VARCHAR(255), created_at DATETIME)"
            )
        )
    vieja.dispose()

    engine = make_engine(url)

    insp = inspect(engine)
    assert "recordatorio_enviado_at" in {c["name"] for c in insp.get_columns("tasks")}
    assert "wa_cifrado" in {c["name"] for c in insp.get_columns("users")}
    assert "task_changes" in insp.get_table_names()
    engine.dispose()


def test_en_postgres_se_agrega_el_estado_cancelada_al_tipo_enum():
    assert "ALTER TYPE estadotarea ADD VALUE IF NOT EXISTS 'CANCELADA'" in db.sentencias_enum()
