"""Tests for Web UI routes."""

from __future__ import annotations

import pytest
import pytest_asyncio

from fastapi.testclient import TestClient

from mymemex.app import create_app
from mymemex.config import AppConfig
from mymemex.storage.database import get_session, init_database


# --- Fixtures ---


@pytest.fixture
def web_config(tmp_path):
    """Config for web tests with temp directories."""
    watch_dir = tmp_path / "watch"
    watch_dir.mkdir()
    return AppConfig(
        debug=True,
        log_level="DEBUG",
        watch={},
        database={"path": str(tmp_path / "test.db")},
        server={"host": "127.0.0.1", "port": 0},
    )


@pytest_asyncio.fixture
async def web_db(web_config):
    """Initialize database for web tests."""
    import mymemex.storage.database as db_module

    await init_database(web_config.database.path)
    yield
    if db_module._engine:
        await db_module._engine.dispose()
        db_module._engine = None
        db_module._session_factory = None


@pytest_asyncio.fixture
async def seeded_web_db(web_db):
    """Seed database with test data for web tests."""
    async with get_session() as session:
        from mymemex.storage.repositories import (
            ChunkRepository,
            DocumentRepository,
            TagRepository,
        )

        doc_repo = DocumentRepository(session)
        chunk_repo = ChunkRepository(session)
        tag_repo = TagRepository(session)

        doc = await doc_repo.create(
            content_hash="webhash123",
            quick_hash="webqh123",
            file_size=2048,
            original_path="/test/web-test.pdf",
            original_filename="web-test.pdf",
            mime_type="application/pdf",
            file_modified_at=1700000000.0,
        )

        await chunk_repo.create(
            document_id=doc.id,
            chunk_index=0,
            text="Insurance policy coverage details for web testing.",
            char_count=50,
            page_number=1,
            extraction_method="native",
        )
        await session.commit()

        await tag_repo.add_to_document(doc.id, "test-tag")

    return doc.id


@pytest.fixture
def web_client(web_config, seeded_web_db):
    """TestClient with initialized + seeded database."""
    app = create_app(web_config)
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def empty_client(web_config, web_db):
    """TestClient with initialized but empty database."""
    app = create_app(web_config)
    return TestClient(app, raise_server_exceptions=False)


# --- Document List ---


def test_document_list_redirects_to_library(web_client):
    """GET /ui/ lands on the search page, which lists the library."""
    resp = web_client.get("/ui/", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"] == "/ui/search"


def test_document_list_redirect_keeps_filters(web_client):
    """Old /ui/?tag=…&status=… links map onto the search page's filters."""
    resp = web_client.get("/ui/?tag=test-tag&status=waiting_llm", follow_redirects=False)
    assert resp.headers["location"] == "/ui/search?tag=test-tag&state=working"


def test_document_list_shows_documents(web_client):
    """Following the redirect shows the seeded document."""
    resp = web_client.get("/ui/")
    assert resp.status_code == 200
    assert "web-test.pdf" in resp.text


def test_document_list_empty_state(empty_client):
    """An empty library explains how to add documents."""
    resp = empty_client.get("/ui/")
    assert resp.status_code == 200
    assert "Your archive is empty" in resp.text


def test_library_tag_and_state_filters(web_client):
    """Tag and processing-state filters narrow the library."""
    assert "1 document" in web_client.get("/ui/search?tag=test-tag").text
    assert "0 documents" in web_client.get("/ui/search?tag=nope").text
    # The seeded document was never processed, so it is still being read.
    assert "1 document" in web_client.get("/ui/search?state=working").text
    assert "0 documents" in web_client.get("/ui/search?state=failed").text
    assert "Tagged <b>test-tag</b>" in web_client.get("/ui/search?tag=test-tag").text


def test_library_sort_options(web_client):
    """Browsing offers date, added and title order; bad values fall back."""
    resp = web_client.get("/ui/search?sort=title")
    assert '<option value="title" selected>Title A–Z</option>' in resp.text
    resp = web_client.get("/ui/search?sort=relevance")
    assert '<option value="date" selected>Newest document first</option>' in resp.text


# --- Document Detail ---


def test_document_detail_valid(web_client, seeded_web_db):
    """GET /ui/document/{id} returns 200 for valid document."""
    doc_id = seeded_web_db
    resp = web_client.get(f"/ui/document/{doc_id}")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "web-test.pdf" in resp.text


def test_document_detail_shows_chunks(web_client, seeded_web_db):
    """Document detail page shows chunk content."""
    doc_id = seeded_web_db
    resp = web_client.get(f"/ui/document/{doc_id}")
    assert "Insurance policy coverage" in resp.text


def test_document_detail_shows_tags(web_client, seeded_web_db):
    """Document detail page shows tags."""
    doc_id = seeded_web_db
    resp = web_client.get(f"/ui/document/{doc_id}")
    assert "test-tag" in resp.text


def test_document_detail_not_found(web_client):
    """GET /ui/document/{id} returns 404 for invalid ID."""
    resp = web_client.get("/ui/document/99999")
    assert resp.status_code == 404


# --- Search ---


def test_search_page_no_query_browses_library(web_client):
    """GET /ui/search without a query lists the library newest-first."""
    resp = web_client.get("/ui/search")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert 'id="q"' in resp.text
    assert "1 document" in resp.text
    assert "web-test.pdf" in resp.text


def test_search_page_empty_archive(empty_client):
    """An empty library explains how documents get in."""
    resp = empty_client.get("/ui/search")
    assert resp.status_code == 200
    assert "Your archive is empty" in resp.text


def test_search_with_query(web_client):
    """GET /ui/search?q=insurance returns results."""
    resp = web_client.get("/ui/search?q=insurance")
    assert resp.status_code == 200
    assert "insurance" in resp.text.lower()
    assert "1 match" in resp.text


def test_search_no_results(web_client):
    """Search with no matching query says so and suggests next steps."""
    resp = web_client.get("/ui/search?q=xyznonexistent")
    assert resp.status_code == 200
    assert "Nothing matches" in resp.text
    assert "Words + meaning" in resp.text


def test_search_offers_sort_control_defaulting_to_date(web_client):
    """Search form exposes the sort order, with newest-first preselected."""
    resp = web_client.get("/ui/search?q=insurance")
    assert resp.status_code == 200
    assert 'name="sort"' in resp.text
    assert '<option value="date" selected>Newest document first</option>' in resp.text


def test_search_result_shows_document_date(web_client):
    """Each result shows its date, says when it is not the document's own date."""
    from datetime import datetime

    resp = web_client.get("/ui/search?q=insurance")
    assert resp.status_code == 200

    # Seeded doc has no extracted date, so it falls back to file mtime.
    expected = datetime.fromtimestamp(1700000000.0).strftime("%d.%m.%Y")
    assert expected in resp.text
    assert "no document date" in resp.text
    assert "page 1" in resp.text


def test_search_relevance_sort_selected_when_requested(web_client):
    """sort=relevance is honoured and reflected in the form."""
    resp = web_client.get("/ui/search?q=insurance&sort=relevance")
    assert resp.status_code == 200
    assert '<option value="relevance" selected>Best match first</option>' in resp.text


def test_search_rejects_unknown_sort(web_client):
    """An unknown sort value falls back to the default rather than erroring."""
    resp = web_client.get("/ui/search?q=insurance&sort=bogus")
    assert resp.status_code == 200
    assert '<option value="date" selected>Newest document first</option>' in resp.text


def test_search_category_filter(web_client):
    """An unclassified document is under Other, and not under another kind."""
    other = web_client.get("/ui/search?q=insurance&category=other")
    assert "1 match" in other.text
    insurance = web_client.get("/ui/search?q=insurance&category=insurance")
    assert "0 matches" in insurance.text
    assert "Nothing matches" in insurance.text


def test_search_year_filter_and_facets(web_client):
    """Year facets come from the effective document date and filter results."""
    from datetime import datetime

    y = datetime.fromtimestamp(1700000000.0).strftime("%Y")
    resp = web_client.get("/ui/search?q=insurance")
    assert f"year={y}" in resp.text
    assert "tl-dot" in resp.text
    assert "category=other" in resp.text
    assert "1 match" in web_client.get(f"/ui/search?q=insurance&year={y}").text
    assert "0 matches" in web_client.get("/ui/search?q=insurance&year=1990").text


def test_search_ignores_bad_filters(web_client):
    """Unknown categories and malformed years are dropped, not errors."""
    resp = web_client.get("/ui/search?q=insurance&category=nope&year=20x5")
    assert resp.status_code == 200
    assert "1 match" in resp.text


# --- Tags ---


def test_tags_page(web_client):
    """GET /ui/tags returns 200 with tag data."""
    resp = web_client.get("/ui/tags")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "test-tag" in resp.text
    # Each tag opens the library filtered to it, with its document count.
    assert 'href="/ui/search?tag=test-tag"' in resp.text
    assert "1 document<" in resp.text
    assert 'aria-label="Remove tag test-tag…"' in resp.text


def test_tags_page_empty(empty_client):
    """Tags page with no tags shows empty state."""
    resp = empty_client.get("/ui/tags")
    assert resp.status_code == 200
    assert "No tags yet" in resp.text


# --- Upload ---


def test_upload_page(web_client):
    """GET /ui/upload returns 200 with upload form."""
    resp = web_client.get("/ui/upload")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "Add documents" in resp.text
    # The picker offers exactly the types the inbox ingests.
    assert 'accept=".pdf,.png,.jpg,.jpeg,.tif,.tiff,.bmp,.webp' in resp.text
    assert 'href="/ui/admin/watch-folders"' in resp.text


# --- Static Files ---


def test_static_css(web_client):
    """The design system's stylesheets are served."""
    for path in ("/ui/static/css/signage.css", "/ui/static/css/fonts.css"):
        resp = web_client.get(path)
        assert resp.status_code == 200
        assert "text/css" in resp.headers["content-type"]


def test_no_runtime_css_framework(web_client):
    """Every page is on signage.css: no Tailwind runtime or legacy stylesheet."""
    for page in ("/ui/search", "/ui/tags", "/ui/upload", "/ui/admin/settings", "/ui/admin/queue", "/ui/login"):
        html = web_client.get(page).text
        assert "cdn.tailwindcss.com" not in html, page
        assert "style.css" not in html, page


@pytest.mark.parametrize("path,heading", [
    ("/ui/admin/settings", "<h1>Settings</h1>"),
    ("/ui/admin/watch-folders", "<h1>Watch folders</h1>"),
    ("/ui/admin/routing", "<h1>Routing rules</h1>"),
    ("/ui/admin/backup", "<h1>Backup</h1>"),
    ("/ui/admin/mcp", "<h1>MCP access</h1>"),
    ("/ui/admin/users", "<h1>Users</h1>"),
    ("/ui/admin/queue", "<h1>Queue</h1>"),
    ("/ui/admin/logs", "<h1>Logs</h1>"),
    ("/ui/admin/setup", "<h1>Welcome to MyMemex</h1>"),
])
def test_admin_pages_render(web_client, path, heading):
    """Admin pages render in the design system, with inline editors instead of modals."""
    resp = web_client.get(path)
    assert resp.status_code == 200
    assert heading in resp.text
    assert "fixed inset-0" not in resp.text
    assert "confirm(" not in resp.text and "alert(" not in resp.text


# --- Signage system: document detail, categories, formatting ---


def test_document_detail_reports_missing_file(web_client, seeded_web_db):
    """A document whose file is gone says so instead of embedding an error."""
    resp = web_client.get(f"/ui/document/{seeded_web_db}")
    assert resp.status_code == 200
    assert "File not found" in resp.text
    assert "<iframe" not in resp.text
    assert "Back to search" in resp.text


def test_category_groups_cover_both_vocabularies():
    from mymemex.services.categories import group_for

    assert group_for("vehicle_document").key == "vehicle"
    assert group_for("vehicle").key == "vehicle"
    assert group_for("insurance_policy").key == group_for("insurance").key == "insurance"
    assert group_for(None).key == "other"
    assert group_for("something_new").key == "other"


def test_formatting_matches_german_documents():
    from mymemex.web.formatting import dmy, field_label, filesize, money

    assert money(1284.0) == "1.284,00 €"
    assert money(-5.5, "USD") == "-5,50 $"
    assert dmy("2025-02-12") == "12.02.2025"
    assert dmy("2025-02-12T10:00:00") == "12.02.2025"
    assert field_label("einkommensteuer_festgesetzt") == "Einkommensteuer festgesetzt"
    assert filesize(204 * 1024) == "204 KB"
