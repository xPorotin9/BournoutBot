"""Bases creadas antes de que existiera una columna siguen funcionando."""

from sqlalchemy import create_engine, inspect, text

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
