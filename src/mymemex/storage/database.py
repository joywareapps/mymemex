"""Database engine and session management."""

from __future__ import annotations

import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

import structlog
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from .models import Base

log = structlog.get_logger()

_engine = None
_session_factory = None


async def init_database(db_path: Path) -> None:
    """Initialize the database engine and create tables."""
    global _engine, _session_factory

    # Ensure parent directory exists
    db_path.parent.mkdir(parents=True, exist_ok=True)

    url = f"sqlite+aiosqlite:///{db_path}"
    _engine = create_async_engine(
        url,
        echo=False,
        connect_args={"timeout": 60},  # aiosqlite busy-wait timeout (seconds)
    )
    _session_factory = async_sessionmaker(_engine, expire_on_commit=False)

    # Set SQLite pragmas for performance
    @event.listens_for(_engine.sync_engine, "connect")
    def set_sqlite_pragma(dbapi_conn, connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=60000")  # 60s matches connect_args timeout
        cursor.execute("PRAGMA cache_size=-64000")
        cursor.close()

    # Create all tables
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Add any columns introduced after the initial schema (lightweight migrations)
    async with _engine.begin() as conn:
        result = await conn.execute(text("PRAGMA table_info(documents)"))
        existing_cols = {row[1] for row in result}
        _new_document_cols = [
            ("page_images", "TEXT"),  # multi-page image sequences
        ]
        for col_name, col_type in _new_document_cols:
            if col_name not in existing_cols:
                await conn.execute(
                    text(f"ALTER TABLE documents ADD COLUMN {col_name} {col_type}")
                )

    async with _engine.begin() as conn:
        await _ensure_fts(conn)

    log.info("Database initialized", path=str(db_path))


# Word index: whole words, diacritics folded (ü -> u). The English Porter
# stemmer used previously mangled German; stemming now happens query-side.
_WORD_TOKENIZER = "unicode61 remove_diacritics 2"

# Substring index, so "zeugnis" finds "Jahreszeugnis". remove_diacritics for
# trigram needs SQLite 3.45+; older builds (e.g. Debian bookworm) go without.
TRIGRAM_TOKENIZER = (
    "trigram remove_diacritics 1"
    if sqlite3.sqlite_version_info >= (3, 45, 0)
    else "trigram"
)

# Rebuilds the searchable metadata row (title, filename, tags, extracted
# fields...) for every document matching {where}.
_DOC_FTS_REFRESH = """
    DELETE FROM documents_fts WHERE rowid IN (SELECT d.id FROM documents d WHERE {where});
    INSERT INTO documents_fts(rowid, title, filename, summary, category, tags, fields)
    SELECT d.id,
           COALESCE(d.title, '') || ' ' || COALESCE(d.author, ''),
           d.original_filename,
           COALESCE(d.summary, ''),
           COALESCE(d.category, ''),
           COALESCE((SELECT group_concat(t.name, ' ') FROM document_tags dt
                     JOIN tags t ON t.id = dt.tag_id WHERE dt.document_id = d.id), ''),
           COALESCE((SELECT group_concat(f.value_text, ' ') FROM document_fields f
                     WHERE f.document_id = d.id), '')
    FROM documents d WHERE {where};
"""


async def _fts_sql(conn, name: str) -> str | None:
    result = await conn.execute(
        text("SELECT sql FROM sqlite_master WHERE name = :name"), {"name": name}
    )
    return result.scalar()


async def _ensure_fts(conn) -> None:
    """Create (or migrate) the FTS5 indexes and the triggers keeping them in sync."""
    existing = await _fts_sql(conn, "chunks_fts")
    if existing and _WORD_TOKENIZER not in existing:
        log.info("Migrating chunks_fts tokenizer", tokenizer=_WORD_TOKENIZER)
        await conn.execute(text("DROP TABLE chunks_fts"))
        existing = None

    for table, tokenizer, fresh in (
        ("chunks_fts", _WORD_TOKENIZER, existing is None),
        ("chunks_fts_tri", TRIGRAM_TOKENIZER, await _fts_sql(conn, "chunks_fts_tri") is None),
    ):
        await conn.execute(
            text(f"""
            CREATE VIRTUAL TABLE IF NOT EXISTS {table} USING fts5(
                text,
                document_id UNINDEXED,
                content='chunks',
                content_rowid='id',
                tokenize='{tokenizer}'
            )
        """)
        )
        if fresh:
            await conn.execute(text(f"INSERT INTO {table}({table}) VALUES('rebuild')"))

    # Triggers to keep the chunk indexes in sync
    for suffix, table in (("", "chunks_fts"), ("_tri", "chunks_fts_tri")):
        insert = f"""
            INSERT INTO {table}(rowid, text, document_id)
            VALUES (new.id, new.text, new.document_id);"""
        delete = f"""
            INSERT INTO {table}({table}, rowid, text, document_id)
            VALUES('delete', old.id, old.text, old.document_id);"""
        for name, sql_event, body in (
            ("ai", "INSERT", insert),
            ("ad", "DELETE", delete),
            ("au", "UPDATE", delete + insert),
        ):
            await conn.execute(
                text(f"""
                CREATE TRIGGER IF NOT EXISTS chunks{suffix}_{name}
                AFTER {sql_event} ON chunks BEGIN {body}
                END
            """)
            )

    # Document metadata index
    docs_fresh = await _fts_sql(conn, "documents_fts") is None
    await conn.execute(
        text(f"""
        CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
            title, filename, summary, category, tags, fields,
            tokenize='{TRIGRAM_TOKENIZER}'
        )
    """)
    )
    if docs_fresh:
        for statement in _DOC_FTS_REFRESH.format(where="1").split(";"):
            if statement.strip():
                await conn.execute(text(statement))

    for name, trigger_on, where in (
        ("documents_meta_ai", "AFTER INSERT ON documents", "d.id = new.id"),
        (
            "documents_meta_au",
            "AFTER UPDATE OF title, author, original_filename, summary, category ON documents",
            "d.id = new.id",
        ),
        ("document_tags_meta_ai", "AFTER INSERT ON document_tags", "d.id = new.document_id"),
        ("document_tags_meta_ad", "AFTER DELETE ON document_tags", "d.id = old.document_id"),
        (
            "tags_meta_au",
            "AFTER UPDATE OF name ON tags",
            "d.id IN (SELECT document_id FROM document_tags WHERE tag_id = new.id)",
        ),
        ("document_fields_meta_ai", "AFTER INSERT ON document_fields", "d.id = new.document_id"),
        ("document_fields_meta_au", "AFTER UPDATE ON document_fields", "d.id = new.document_id"),
        ("document_fields_meta_ad", "AFTER DELETE ON document_fields", "d.id = old.document_id"),
    ):
        await conn.execute(
            text(f"""
            CREATE TRIGGER IF NOT EXISTS {name} {trigger_on} BEGIN
                {_DOC_FTS_REFRESH.format(where=where)}
            END
        """)
        )
    await conn.execute(
        text("""
        CREATE TRIGGER IF NOT EXISTS documents_meta_ad AFTER DELETE ON documents BEGIN
            DELETE FROM documents_fts WHERE rowid = old.id;
        END
    """)
    )


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Get an async database session."""
    if _session_factory is None:
        raise RuntimeError("Database not initialized. Call init_database() first.")
    async with _session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


def get_engine():
    """Get the database engine (for direct use in special cases)."""
    if _engine is None:
        raise RuntimeError("Database not initialized. Call init_database() first.")
    return _engine
