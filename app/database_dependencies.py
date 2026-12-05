"""Lazy SQLAlchemy session dependency for API routes."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Iterator

from sqlalchemy.orm import Session, sessionmaker

from app.database import create_store

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=1)
def _session_factory() -> sessionmaker[Session]:
    configured_path = os.environ.get("OPENGUARD_DB_PATH")
    database_path = (
        Path(configured_path).expanduser().resolve()
        if configured_path
        else PROJECT_ROOT / "data" / "openguard.sqlite3"
    )
    _engine, factory = create_store(database_path)
    return factory


def get_db() -> Iterator[Session]:
    """Yield a request-scoped database session; create the local schema lazily."""
    session = _session_factory()()
    try:
        yield session
    finally:
        session.close()
