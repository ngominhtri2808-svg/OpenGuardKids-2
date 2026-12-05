"""SQLite engine setup for the server-side store."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import Engine, URL, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.models import Base


def create_store(database_path: str | Path) -> tuple[Engine, sessionmaker[Session]]:
    """Create the SQLite schema and return an engine and session factory.

    This is an initial learning schema. Existing schema changes require an
    explicit migration; ``create_all`` does not alter existing tables.
    """
    path = Path(database_path).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(
        URL.create("sqlite+pysqlite", database=str(path)),
        connect_args={"check_same_thread": False, "timeout": 5},
    )

    @event.listens_for(engine, "connect")
    def set_connection_pragmas(dbapi_connection: object, _connection_record: object) -> None:
        cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()

    with engine.connect() as connection:
        mode = connection.exec_driver_sql("PRAGMA journal_mode=WAL").scalar_one()
        if str(mode).lower() != "wal":
            raise RuntimeError(f"SQLite WAL could not be enabled (returned {mode!r})")
        connection.commit()

    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    return engine, sessions
