"""Motor y sesiones de base de datos.

Desarrollo: SQLite local. Piloto: Supabase (PostgreSQL). La unica diferencia
es `DATABASE_URL`; el resto del codigo no distingue entre uno y otro.
"""

from sqlalchemy import Engine, create_engine, inspect, text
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
    _agregar_columnas_nuevas(engine)
    if engine.dialect.name == "postgresql":
        _ampliar_enums(engine)
        _activar_rls(engine)
    return engine


# Columnas agregadas cuando ya habia bases en uso. `create_all` crea las tablas
# que faltan pero no las columnas, asi que se agregan aqui. Todas aceptan NULL,
# por eso las filas que ya existian no necesitan un valor.
_COLUMNAS_NUEVAS = {
    "tasks": {"hora_fin": "TIME", "recordatorio_enviado_at": "TIMESTAMP WITH TIME ZONE"},
    "users": {"wa_cifrado": "TEXT"},
}


def _agregar_columnas_nuevas(engine: Engine) -> None:
    inspector = inspect(engine)
    with engine.begin() as conexion:
        for tabla, columnas in _COLUMNAS_NUEVAS.items():
            existentes = {c["name"] for c in inspector.get_columns(tabla)}
            for nombre, tipo in columnas.items():
                if nombre not in existentes:
                    conexion.execute(text(f"ALTER TABLE {tabla} ADD COLUMN {nombre} {tipo}"))


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


def sentencias_enum() -> list[str]:
    """Valores de enum agregados despues de crear las tablas.

    En PostgreSQL un Enum de SQLAlchemy es un tipo propio, y `create_all` no le
    agrega valores nuevos. En SQLite es texto y no hace falta nada.
    """
    return ["ALTER TYPE estadotarea ADD VALUE IF NOT EXISTS 'CANCELADA'"]


def _ampliar_enums(engine: Engine) -> None:
    with engine.begin() as conexion:
        for sentencia in sentencias_enum():
            conexion.execute(text(sentencia))


def sentencias_rls(tablas: list[str]) -> list[str]:
    return [f"ALTER TABLE {tabla} ENABLE ROW LEVEL SECURITY" for tabla in tablas]


def _activar_rls(engine: Engine) -> None:
    """Cierra la API publica de Supabase sobre las tablas del bot (RNF-0003).

    Supabase expone cada tabla del esquema public por su API REST. Con RLS
    activo y sin ninguna politica, esa API no puede leer ni escribir nada. El
    bot se conecta como duenio de las tablas, asi que RLS no lo afecta.
    Activarlo dos veces no tiene efecto, por eso corre en cada arranque.
    """
    with engine.begin() as conexion:
        for sentencia in sentencias_rls(sorted(Base.metadata.tables)):
            conexion.execute(text(sentencia))
