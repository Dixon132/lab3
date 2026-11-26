from urllib.parse import unquote
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings


def _build_engine_url(raw_url: str):
    u = raw_url.strip().strip('"').strip("'")
    if u.startswith("sqlite"):
        return u
    # Parse manual por el ÚLTIMO '@' para soportar contraseñas con '@', '#', '!', etc.
    if "://" in u:
        scheme, rest = u.split("://", 1)
    else:
        return u
    if "@" not in rest:
        return u
    userinfo, hostpart = rest.rsplit("@", 1)
    if ":" in userinfo:
        username, password = userinfo.split(":", 1)
    else:
        username, password = userinfo, ""
    username = unquote(username)
    password = unquote(password)

    # Separar query string (?sslmode=require...)
    query = {}
    if "?" in hostpart:
        hostpart, qs = hostpart.split("?", 1)
        for pair in qs.split("&"):
            if "=" in pair:
                k, v = pair.split("=", 1)
                query[k] = v

    if "/" in hostpart:
        host_port, database = hostpart.split("/", 1)
    else:
        host_port, database = hostpart, "postgres"

    if ":" in host_port:
        host, port_str = host_port.rsplit(":", 1)
        port = int(port_str)
    else:
        host, port = host_port, 5432

    if "sslmode" not in query and "supabase.com" in host:
        query["sslmode"] = "require"

    return URL.create(
        drivername="postgresql+psycopg",
        username=username,
        password=password,
        host=host,
        port=port,
        database=database or "postgres",
        query=query,
    )


engine_url = _build_engine_url(settings.database_url)
if isinstance(engine_url, URL):
    print(f"[DB] Conectando a host='{engine_url.host}' port={engine_url.port} user='{engine_url.username}' db='{engine_url.database}'")
    # prepare_threshold=None es obligatorio para Supabase Transaction Pooler (:6543) con psycopg3
    connect_args = {"prepare_threshold": None}
else:
    print(f"[DB] Conectando a SQLite: {engine_url}")
    connect_args = {"check_same_thread": False}

engine = create_engine(engine_url, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
