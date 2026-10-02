import pytest

from app.storage.db import make_engine, make_session_factory


@pytest.fixture()
def session():
    """Base SQLite en memoria, nueva y vacia para cada prueba."""
    engine = make_engine("sqlite:///:memory:")
    factory = make_session_factory(engine)
    with factory() as s:
        yield s
    engine.dispose()
