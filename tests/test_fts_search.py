"""Keyword search: German compounds, umlauts, query syntax, metadata, snippets."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest
from sqlalchemy import text

from mymemex.services.search import SearchService
from mymemex.storage.fts_query import make_snippet, parse_query, spelling_variants
from mymemex.storage.repositories import (
    ChunkRepository,
    DocumentRepository,
    TagRepository,
)


async def _doc(session, seed: str, body: str, *, title=None, when=None):
    doc_repo = DocumentRepository(session)
    doc = await doc_repo.create(
        content_hash=seed * 64,
        quick_hash=f"100:{seed * 16}",
        file_size=1024,
        original_path=f"/tmp/{seed}.pdf",
        original_filename=f"{seed}.pdf",
        mime_type="application/pdf",
        file_modified_at=1700000000.0,
    )
    if title is not None:
        doc.title = title
    if when is not None:
        doc.document_date = when
    await session.flush()
    if body:
        await ChunkRepository(session).create(
            document_id=doc.id,
            chunk_index=0,
            text=body,
            char_count=len(body),
            page_number=1,
            extraction_method="pymupdf_native",
        )
    return doc


async def _ids(session, config, query: str) -> set[int]:
    results, total = await SearchService(session, config).keyword_search(query)
    assert total == len(results)
    return {r["document_id"] for r in results}


# --- Query parsing ---------------------------------------------------------


def test_parse_never_passes_raw_syntax():
    for raw in ['steuer-bescheid', '2024:', 'AND', 'a"b', 'NEAR(x y)', '*', '-', '"unterminated']:
        parsed = parse_query(raw)
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
        if parsed.word_query():
            conn.execute("SELECT * FROM t WHERE t MATCH ?", (parsed.word_query(),)).fetchall()


def test_parse_operators():
    parsed = parse_query('rechnung OR quittung "deutsche bahn" -storno')
    assert [[t.text for t in g] for g in parsed.groups] == [
        ["rechnung", "quittung"],
        ["deutsche bahn"],
    ]
    assert [t.text for t in parsed.excluded] == ["storno"]


def test_only_exclusions_is_empty():
    assert parse_query("-storno").word_query() is None


def test_spelling_variants():
    assert "prüfung" in spelling_variants("pruefung")
    assert "pruefung" in spelling_variants("prüfung")
    assert "straße" in spelling_variants("strasse")


def test_short_terms_skip_substring_query():
    assert parse_query("zeugnis ab").substring_query() is None
    assert parse_query("zeugnis").substring_query() is not None


# --- Search behaviour ------------------------------------------------------


@pytest.mark.asyncio
async def test_substring_finds_compound(db_session, test_config):
    compound = await _doc(db_session, "a", "Jahreszeugnis Schuljahr 2023/24")
    plain = await _doc(db_session, "b", "Zeugnis der Grundschule")
    await _doc(db_session, "c", "Stromrechnung Mai")
    await db_session.commit()

    assert await _ids(db_session, test_config, "zeugnis") == {compound.id, plain.id}


@pytest.mark.asyncio
async def test_whole_word_hits_rank_before_substring_hits(db_session, test_config):
    compound = await _doc(db_session, "a", "Jahreszeugnis Schuljahr 2023/24")
    plain = await _doc(db_session, "b", "Zeugnis der Grundschule")
    await db_session.commit()

    results, _ = await SearchService(db_session, test_config).keyword_search(
        "zeugnis", sort="relevance"
    )
    assert [r["document_id"] for r in results] == [plain.id, compound.id]


@pytest.mark.asyncio
async def test_german_inflection(db_session, test_config):
    doc = await _doc(db_session, "a", "Zeugnis der Grundschule")
    await db_session.commit()

    assert await _ids(db_session, test_config, "Zeugnisse") == {doc.id}


@pytest.mark.asyncio
async def test_umlaut_transliteration(db_session, test_config):
    umlaut = await _doc(db_session, "a", "Ergebnis der Prüfung")
    ascii_ = await _doc(db_session, "b", "Pruefung bestanden")
    await db_session.commit()

    assert await _ids(db_session, test_config, "pruefung") == {umlaut.id, ascii_.id}
    assert await _ids(db_session, test_config, "Prüfung") == {umlaut.id, ascii_.id}


@pytest.mark.asyncio
async def test_special_characters_do_not_error(db_session, test_config):
    doc = await _doc(db_session, "a", "Steuer-Bescheid 2024: Einkommensteuer")
    await db_session.commit()

    assert await _ids(db_session, test_config, "steuer-bescheid") == {doc.id}
    assert await _ids(db_session, test_config, "2024:") == {doc.id}
    assert await _ids(db_session, test_config, "AND") == set()


@pytest.mark.asyncio
async def test_exclusion(db_session, test_config):
    keep = await _doc(db_session, "a", "Rechnung Strom")
    await _doc(db_session, "b", "Rechnung Storno")
    await db_session.commit()

    assert await _ids(db_session, test_config, "rechnung -storno") == {keep.id}


@pytest.mark.asyncio
async def test_metadata_title_and_tags_are_searchable(db_session, test_config):
    titled = await _doc(db_session, "a", "Seite 1 von 2", title="Jahreszeugnis Lisa")
    tagged = await _doc(db_session, "b", "Seite 1 von 3")
    await TagRepository(db_session).add_to_document(tagged.id, "Versicherung")
    await db_session.commit()

    assert await _ids(db_session, test_config, "zeugnis") == {titled.id}
    assert await _ids(db_session, test_config, "versicherung") == {tagged.id}


@pytest.mark.asyncio
async def test_metadata_index_follows_updates_and_deletes(db_session, test_config):
    doc = await _doc(db_session, "a", "Seite 1", title="Altvertrag")
    await db_session.commit()
    assert await _ids(db_session, test_config, "altvertrag") == {doc.id}

    doc.title = "Mietvertrag"
    await db_session.commit()
    assert await _ids(db_session, test_config, "altvertrag") == set()
    assert await _ids(db_session, test_config, "mietvertrag") == {doc.id}

    await DocumentRepository(db_session).delete(doc.id)
    await db_session.commit()
    count = await db_session.execute(text("SELECT COUNT(*) FROM documents_fts"))
    assert count.scalar() == 0


@pytest.mark.asyncio
async def test_document_list_filter_uses_same_matching(db_session, test_config):
    doc = await _doc(db_session, "a", "Jahreszeugnis 2024", when=date(2024, 7, 1))
    await db_session.commit()

    docs, total = await DocumentRepository(db_session).list_documents(q="zeugnis")
    assert total == 1 and docs[0].id == doc.id


@pytest.mark.asyncio
async def test_porter_index_is_migrated(test_config):
    """An existing database with the old porter tokenizer is rebuilt on startup."""
    import mymemex.storage.database as db_module

    path = test_config.database.path
    await db_module.init_database(path)
    async with db_module.get_session() as session:
        await _doc(session, "a", "Jahreszeugnis 2024")
        await session.commit()
        await session.execute(text("DROP TABLE chunks_fts"))
        await session.execute(text("DROP TABLE chunks_fts_tri"))
        await session.execute(text(
            "CREATE VIRTUAL TABLE chunks_fts USING fts5(text, document_id UNINDEXED, "
            "content='chunks', content_rowid='id', tokenize='porter unicode61')"
        ))
        await session.commit()
    await db_module._engine.dispose()

    await db_module.init_database(path)
    try:
        async with db_module.get_session() as session:
            sql = (await session.execute(
                text("SELECT sql FROM sqlite_master WHERE name = 'chunks_fts'")
            )).scalar()
            assert "porter" not in sql
            assert len(await _ids(session, test_config, "zeugnis")) == 1
            assert len(await _ids(session, test_config, "jahreszeugnis")) == 1
    finally:
        await db_module._engine.dispose()
        db_module._engine = None
        db_module._session_factory = None


# --- Snippets --------------------------------------------------------------


def test_snippet_escapes_html_and_highlights():
    snippet = make_snippet('<script>alert(1)</script> Jahreszeugnis', parse_query("zeugnis"))
    assert "<script>" not in snippet
    assert "&lt;script&gt;" in snippet
    assert "Jahres<mark>zeugnis</mark>" in snippet


def test_snippet_highlights_folded_umlauts():
    snippet = make_snippet("Ergebnis der Prüfung", parse_query("pruefung"))
    assert "<mark>Prüfung</mark>" in snippet


def test_snippet_windows_long_text():
    body = ("lorem ipsum " * 100) + "Steuerbescheid " + ("dolor sit " * 100)
    snippet = make_snippet(body, parse_query("steuerbescheid"))
    assert snippet.startswith("...") and snippet.endswith("...")
    assert "<mark>Steuerbescheid</mark>" in snippet
    assert len(snippet) < 400
