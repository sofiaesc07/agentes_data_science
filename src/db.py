"""Motor SQLite, sesiones e inicialización versionada del esquema."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event, inspect, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from src.models import Base, SchemaVersion

SCHEMA_VERSION = 3


def normalize_url(url: str) -> str:
    """Acepta URLs de Postgres de Neon/Supabase/Render ("postgres://...") y usa el driver psycopg 3."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


class Database:
    def __init__(self, url: str):
        url = normalize_url(url)
        self.is_sqlite = url.startswith("sqlite")
        if self.is_sqlite and ":memory:" not in url:
            Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
        self.url = url
        if self.is_sqlite:
            self.engine: Engine = create_engine(url, future=True, connect_args={"check_same_thread": False})

            @event.listens_for(self.engine, "connect")
            def _fk_on(dbapi_conn, _):  # noqa: ANN001
                cur = dbapi_conn.cursor()
                cur.execute("PRAGMA foreign_keys=ON")
                cur.execute("PRAGMA journal_mode=WAL")
                cur.close()
        else:
            self.engine = create_engine(url, future=True, pool_pre_ping=True, pool_recycle=300)

        self._factory = sessionmaker(bind=self.engine, expire_on_commit=False, future=True)

    def _add_missing_columns(self) -> None:
        """Migración aditiva: agrega columnas nuevas (siempre opcionales) a tablas existentes."""
        insp = inspect(self.engine)
        existing_tables = set(insp.get_table_names())
        with self.engine.begin() as conn:
            for table in Base.metadata.sorted_tables:
                if table.name not in existing_tables:
                    continue
                have = {c["name"] for c in insp.get_columns(table.name)}
                for col in table.columns:
                    if col.name not in have and col.nullable:
                        ddl_type = col.type.compile(dialect=self.engine.dialect)
                        conn.execute(text(f'ALTER TABLE {table.name} ADD COLUMN {col.name} {ddl_type}'))

    def init_schema(self) -> int:
        Base.metadata.create_all(self.engine)
        self._add_missing_columns()
        with self.session() as s:
            current = s.scalar(select(SchemaVersion.version).order_by(SchemaVersion.version.desc()))
            if current is None or current < SCHEMA_VERSION:
                s.add(SchemaVersion(version=SCHEMA_VERSION))
                current = SCHEMA_VERSION
            # Futuras migraciones: if current < 2: ...; s.add(SchemaVersion(version=2))
        return current

    @contextmanager
    def session(self) -> Iterator[Session]:
        s = self._factory()
        try:
            yield s
            s.commit()
        except Exception:
            s.rollback()
            raise
        finally:
            s.close()

    def dispose(self) -> None:
        self.engine.dispose()
