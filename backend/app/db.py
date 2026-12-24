"""The SQLite connection."""

from collections.abc import Iterator
from pathlib import Path

from sqlmodel import Session, create_engine

DB_FILE = Path(__file__).resolve().parent.parent / "claims.db"

# FastAPI answers requests from several threads, so SQLite must allow that.
engine = create_engine(f"sqlite:///{DB_FILE}", connect_args={"check_same_thread": False})


def get_session() -> Iterator[Session]:
    """FastAPI opens one session per request and closes it afterwards."""
    with Session(engine) as session:
        yield session
