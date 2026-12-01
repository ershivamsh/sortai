"""Database engine, session factory and init helpers.

SQLite is the prototype default (zero configuration, reproducible on any demo
laptop). ``DATABASE_URL`` can point at PostgreSQL with no code change; that is
the intended production swap and must be verified separately before use.
"""

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from backend.config import settings


class Base(DeclarativeBase):
    pass


def _engine_kwargs(url: str) -> dict:
    if url.startswith("sqlite"):
        return {"connect_args": {"check_same_thread": False}}
    return {}


engine = create_engine(settings.database_url, **_engine_kwargs(settings.database_url))
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables. Prototype uses create_all; Alembic is future work."""
    Path("data").mkdir(parents=True, exist_ok=True)
    from backend import models  # noqa: F401  (register mappers)

    Base.metadata.create_all(bind=engine)
