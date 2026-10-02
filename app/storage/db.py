"""Motor y sesiones de base de datos.

Desarrollo: SQLite local. Piloto: Supabase (PostgreSQL). La unica diferencia
es `DATABASE_URL`; el resto del codigo no distingue entre uno y otro.
"""

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.storage.models import Base


def make_engine(url: str) -> Engine:
    opciones: dict = {}
    if url.startswith("sqlite"):
        opciones["connect_args"] = {"check_same_thread": False}
        if ":memory:" in url:
            # Sin esto cada conexion veria una base vacia distinta.
            opciones["poolclass"] = StaticPool
    else:
        # Supabase cierra conexiones ociosas; reciclarlas evita errores raros.
        opciones["pool_pre_ping"] = True
        opciones["pool_recycle"] = 300

    engine = create_engine(url, **opciones)
    Base.metadata.create_all(engine)
    return engine


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)
