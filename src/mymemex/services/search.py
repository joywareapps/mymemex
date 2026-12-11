"""Search orchestration across keyword, semantic, and hybrid modes."""

from __future__ import annotations

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import AppConfig
from ..storage.repositories import (
    ChunkRepository,
    DocumentFieldRepository,
    DocumentRepository,
    TagRepository,
)
from . import categories as cats
from .exceptions import ServiceError, ServiceUnavailableError

log = structlog.get_logger()


class SearchService:
    """Search orchestration across keyword, semantic, and hybrid modes."""

    def __init__(self, session: AsyncSession, config: AppConfig):
        self.session = session
        self.config = config
        self.chunk_repo = ChunkRepository(session)
        self.doc_repo = DocumentRepository(session)
        self.tag_repo = TagRepository(session)
        self.field_repo = DocumentFieldRepository(session)

    async def keyword_search(
        self,
        query: str,
        page: int = 1,
        per_page: int = 20,
        sort: str = "date",
        category: str | None = None,
        year: str | None = None,
        state: str | None = None,
        tag: str | None = None,
    ) -> tuple[list[dict], int]:
        """Full-text keyword search using SQLite FTS5.

        sort: "date" (newest document first, default) or "relevance".
        category: a display group key (see services/categories.py); year: "YYYY".
        """
        rows, total = await self.chunk_repo.fulltext_search(
            query, page=page, per_page=per_page, sort=sort,
            **self._filter_args(category, year, state, tag),
        )
        results = await self._enrich_keyword_results(rows)
        return results, total

    async def browse(
        self,
        page: int = 1,
        per_page: int = 20,
        category: str | None = None,
        year: str | None = None,
        state: str | None = None,
        tag: str | None = None,
        sort: str = "date",
    ) -> tuple[list[dict], int]:
        """All documents, optionally filtered; no query needed."""
        ids, total = await self.doc_repo.browse(
            page=page, per_page=per_page, sort=sort,
            **self._filter_args(category, year, state, tag),
        )
        results = []
        for doc_id in ids:
            doc = await self.doc_repo.get_by_id(doc_id)
            if doc:
                results.append(await self._doc_result(doc))
        return results, total

    async def facets(self, query: str | None = None, tag: str | None = None) -> dict:
        """Category, state and date facets of the matching documents (within a tag)."""
        if query:
            docs = await self.chunk_repo.fulltext_facets(query, tag=tag)
        else:
            docs = await self.doc_repo.facets(tag=tag)
        return self.group_facets(docs)

    # Processing states as the UI groups them.
    STATE_GROUPS: dict[str, tuple[str, ...]] = {
        "ready": ("processed",),
        "working": ("pending", "processing", "waiting_llm", "waiting_ocr"),
        "failed": ("failed",),
    }

    @classmethod
    def state_for(cls, status: str | None) -> str:
        for key, values in cls.STATE_GROUPS.items():
            if status in values:
                return key
        return "working" if status else ""

    # How many years the date strip spans at most (the newest ones).
    TIMELINE_YEARS = 16

    @classmethod
    def group_facets(cls, docs: list[tuple]) -> dict:
        """Group (category, ISO date) pairs into filter counts and a timeline.

        The timeline places every document at its true date on a linear axis
        from 1 January of the first year to 31 December of the last.
        """
        from datetime import date

        counts: dict[str, int] = {}
        states: dict[str, int] = {}
        dated: list[tuple[date, str]] = []
        for row in docs:
            raw, iso = row[0], row[1]
            if len(row) > 2:
                st = cls.state_for(row[2])
                states[st] = states.get(st, 0) + 1
            key = cats.group_for(raw).key
            counts[key] = counts.get(key, 0) + 1
            if iso and len(iso) >= 10:
                try:
                    dated.append((date.fromisoformat(iso[:10]), key))
                except ValueError:
                    pass
        groups = [(g, counts[g.key]) for g in cats.all_groups() if counts.get(g.key)]

        timeline = None
        if dated:
            dated.sort()
            y1 = dated[-1][0].year
            y0 = max(dated[0][0].year, y1 - cls.TIMELINE_YEARS + 1)
            start, end = date(y0, 1, 1).toordinal(), date(y1 + 1, 1, 1).toordinal()
            span = end - start
            years: dict[int, int] = {}
            dots = []
            stack: dict[int, int] = {}  # dots per ~week bucket, to stack instead of overlap
            for d, key in dated:
                if d.year < y0:
                    continue
                years[d.year] = years.get(d.year, 0) + 1
                left = (d.toordinal() - start) / span * 100
                bucket = int(left * 1.5)
                row = stack.get(bucket, 0)
                stack[bucket] = row + 1
                dots.append({"left": round(left, 2), "cat": key, "row": min(row, 5), "date": d.isoformat()})
            timeline = {
                "dots": dots,
                "years": [
                    {
                        "year": str(y),
                        "left": round((date(y, 1, 1).toordinal() - start) / span * 100, 2),
                        "width": round(
                            (date(y + 1, 1, 1).toordinal() - date(y, 1, 1).toordinal()) / span * 100, 2
                        ),
                        "n": years.get(y, 0),
                    }
                    for y in range(y0, y1 + 1)
                ],
            }
        return {
            "categories": groups,
            "timeline": timeline,
            "states": [(k, states[k]) for k in cls.STATE_GROUPS if states.get(k)],
        }

    @staticmethod
    def matches_filters(
        result: dict, category: str | None, year: str | None,
        state: str | None = None, tag: str | None = None,
    ) -> bool:
        """Post-filter for result lists that were not filtered in SQL (hybrid)."""
        if state and SearchService.state_for(result.get("status")) != state:
            return False
        if tag and tag not in (result.get("tags") or []):
            return False
        if category and cats.group_for(result.get("category")).key != category:
            return False
        if year and (result.get("effective_date") or "")[:4] != year:
            return False
        return True

    @staticmethod
    def _filter_args(
        category: str | None, year: str | None, state: str | None = None, tag: str | None = None
    ) -> dict:
        group = cats.group_by_key(category)
        args: dict = {
            "year": year if year and year.isdigit() and len(year) == 4 else None,
            "states": SearchService.STATE_GROUPS.get(state or ""),
            "tag": tag or None,
        }
        if group is not None:
            args["categories"] = group.raw
            args["other_excludes"] = cats.KNOWN_RAW
        return args

    async def _doc_extras(self, doc) -> dict:
        """Per-document fields the result rows show beside the snippet."""
        if doc is None:
            return {"category": None, "fields": [], "status": None,
                    "last_error": None, "page_count": None, "language": None}
        fields = await self.field_repo.get_by_document(doc.id)
        return {
            "category": doc.category,
            "fields": [
                {
                    "name": f.field_name,
                    "type": f.field_type,
                    "text": f.value_text,
                    "number": f.value_number,
                    "date": f.value_date,
                    "currency": f.currency,
                }
                for f in fields
            ],
            "status": doc.status,
            "last_error": doc.last_error,
            "page_count": doc.page_count,
            "language": doc.language,
        }

    async def _doc_result(self, doc) -> dict:
        """Result row for a document listed without a matching chunk (browse)."""
        tags = await self.tag_repo.get_document_tags(doc.id)
        document_date, effective_date, date_source = self._doc_dates(doc)
        return {
            "document_id": doc.id,
            "title": doc.title,
            "original_filename": doc.original_filename,
            "snippet": None,
            "summary": doc.summary,
            "added_date": doc.ingested_at.isoformat() if doc.ingested_at else None,
            "tags": tags,
            "document_date": document_date,
            "effective_date": effective_date,
            "date_source": date_source,
            **(await self._doc_extras(doc)),
        }

    async def semantic_search(
        self, query: str, limit: int = 10, sort: str = "date"
    ) -> list[dict]:
        """Semantic search using vector embeddings.

        sort: "date" (newest document first, default) or "relevance".
        """
        if not self.config.ai.semantic_search_enabled:
            raise ServiceUnavailableError("Semantic search disabled in configuration")

        from ..intelligence.embedder import Embedder
        from ..storage.vector_store import CHROMADB_AVAILABLE, VectorStore

        if not CHROMADB_AVAILABLE:
            raise ServiceUnavailableError("ChromaDB not installed")

        embedder = Embedder(
            api_base=self.config.llm.api_base,
            embedding_model=self.config.ai.embedding_model,
            provider=self.config.llm.provider,
        )
        if not await embedder.is_available():
            raise ServiceUnavailableError(
                "Embedding model not available (Ollama unreachable)"
            )

        query_embedding = await embedder.embed(query)
        if query_embedding is None:
            raise ServiceError("Failed to generate query embedding")

        vector_store = VectorStore(self.config.database)
        vector_results = vector_store.search(
            query_embedding=query_embedding, n_results=limit
        )

        results = await self._enrich_semantic_results(vector_results)
        return self._apply_sort(results, sort)

    async def hybrid_search(
        self,
        query: str,
        limit: int = 10,
        keyword_weight: float = 0.3,
        sort: str = "date",
    ) -> dict:
        """Hybrid search combining keyword + semantic with RRF merge.

        Falls back to keyword-only when semantic search is unavailable.

        sort: "date" (newest document first, default) or "relevance". Relevance
        always decides *which* results make the cut; sort only orders them.
        """
        keyword_results = await self._keyword_search_raw(query, limit * 2)

        semantic_results: list[dict] = []
        if self.config.ai.semantic_search_enabled:
            try:
                from ..intelligence.embedder import Embedder
                from ..storage.vector_store import CHROMADB_AVAILABLE, VectorStore

                if CHROMADB_AVAILABLE:
                    embedder = Embedder(
                        api_base=self.config.llm.api_base,
                        embedding_model=self.config.ai.embedding_model,
                        provider=self.config.llm.provider,
                    )
                    if await embedder.is_available():
                        query_embedding = await embedder.embed(query)
                        if query_embedding:
                            vector_store = VectorStore(self.config.database)
                            semantic_results = vector_store.search(
                                query_embedding=query_embedding,
                                n_results=limit * 2,
                            )
            except Exception:
                pass  # Graceful degradation

        merged = self._reciprocal_rank_fusion(
            keyword_results, semantic_results, keyword_weight
        )
        enriched = await self._enrich_hybrid_results(merged[:limit])

        return {
            "results": self._apply_sort(enriched, sort),
            "keyword_count": len(keyword_results),
            "semantic_count": len(semantic_results),
        }

    # --- Private helpers ---

    async def _keyword_search_raw(self, query: str, limit: int) -> list[dict]:
        """Run keyword search returning raw results for RRF merging.

        Always relevance-ordered: RRF fuses by *rank*, so feeding it a
        date-ordered list would corrupt the fused scores.
        """
        rows, _ = await self.chunk_repo.fulltext_search(
            query, page=1, per_page=limit, sort="relevance"
        )
        return rows

    # Weakest-to-strongest fallbacks for "the date of this document".
    _DATE_FIELDS = (
        ("document_date", "document"),
        ("created_date", "created"),
        ("file_modified_at", "modified"),
        ("ingested_at", "ingested"),
    )

    @classmethod
    def _doc_dates(cls, doc) -> tuple[str | None, str | None, str | None]:
        """Return (document_date, effective_date, date_source) as ISO strings."""
        if doc is None:
            return None, None, None

        document_date = getattr(doc, "document_date", None)
        for field, source in cls._DATE_FIELDS:
            value = getattr(doc, field, None)
            if value:
                return (
                    document_date.isoformat() if document_date else None,
                    value.isoformat(),
                    source,
                )
        return None, None, None

    @staticmethod
    def _apply_sort(results: list[dict], sort: str) -> list[dict]:
        """Order already-scored results for display.

        Relevance order is whatever the caller produced, so it is left alone.
        Undated results sort last rather than jumping to the top.
        """
        if sort == "relevance":
            return results
        return sorted(
            results,
            key=lambda r: (r.get("effective_date") is not None, r.get("effective_date") or ""),
            reverse=True,
        )

    @staticmethod
    def _reciprocal_rank_fusion(
        keyword_results: list[dict],
        semantic_results: list[dict],
        keyword_weight: float,
        k: int = 60,
    ) -> list[dict]:
        """Merge results using Reciprocal Rank Fusion (RRF).

        RRF score = weight / (k + rank)
        """
        scores: dict[int, dict] = {}

        for rank, result in enumerate(keyword_results):
            chunk_id = result.get("chunk_id") or result.get("id")
            if chunk_id is None:
                continue
            score = keyword_weight / (k + rank + 1)
            if chunk_id not in scores:
                scores[chunk_id] = {
                    "chunk_id": chunk_id,
                    "document_id": result.get("document_id"),
                    "text": result.get("text"),
                    "score": 0.0,
                }
            scores[chunk_id]["score"] += score

        semantic_weight = 1.0 - keyword_weight
        for rank, result in enumerate(semantic_results):
            chunk_id = result["chunk_id"]
            score = semantic_weight / (k + rank + 1)
            if chunk_id not in scores:
                scores[chunk_id] = {
                    "chunk_id": chunk_id,
                    "document_id": result.get("document_id"),
                    "text": result.get("text"),
                    "score": 0.0,
                }
            scores[chunk_id]["score"] += score

        return sorted(scores.values(), key=lambda x: x["score"], reverse=True)

    async def _enrich_keyword_results(self, rows: list[dict]) -> list[dict]:
        """Enrich keyword search results with document info and tags."""
        results = []
        doc_cache: dict[int, object] = {}

        for row in rows:
            doc_id = row["document_id"]
            if doc_id not in doc_cache:
                doc_cache[doc_id] = await self.doc_repo.get_by_id(doc_id)

            doc = doc_cache[doc_id]
            if not doc:
                continue

            tags = await self.tag_repo.get_document_tags(doc_id)
            document_date, effective_date, date_source = self._doc_dates(doc)
            results.append({
                "document_id": doc_id,
                "title": doc.title,
                "original_filename": doc.original_filename,
                "file_path": doc.original_path,
                "page_number": row["page_number"],
                "chunk_index": row["chunk_index"],
                "snippet": row["snippet"],
                "text": row["text"],
                "rank": row["rank"],
                "tags": tags,
                "document_date": document_date,
                "effective_date": effective_date,
                "date_source": date_source,
                **(await self._doc_extras(doc)),
            })

        return results

    async def _enrich_semantic_results(self, vector_results: list[dict]) -> list[dict]:
        """Enrich semantic search results with document info and tags."""
        results = []
        doc_cache: dict[int, object] = {}

        for vr in vector_results:
            doc_id = vr["document_id"]
            if doc_id not in doc_cache:
                doc_cache[doc_id] = await self.doc_repo.get_by_id(doc_id)

            doc = doc_cache.get(doc_id)
            tags = await self.tag_repo.get_document_tags(doc_id) if doc else []
            document_date, effective_date, date_source = self._doc_dates(doc)

            results.append({
                "document_id": doc_id,
                "chunk_id": vr["chunk_id"],
                "title": doc.title if doc else None,
                "original_filename": doc.original_filename if doc else None,
                "text": vr["text"],
                "distance": vr["distance"],
                "tags": tags,
                "document_date": document_date,
                "effective_date": effective_date,
                "date_source": date_source,
                **(await self._doc_extras(doc)),
            })

        return results

    async def _enrich_hybrid_results(self, merged: list[dict]) -> list[dict]:
        """Enrich merged hybrid results with document info and tags."""
        results = []
        doc_cache: dict[int, object] = {}

        for item in merged:
            doc_id = item.get("document_id")
            if doc_id and doc_id not in doc_cache:
                doc_cache[doc_id] = await self.doc_repo.get_by_id(doc_id)

            doc = doc_cache.get(doc_id) if doc_id else None
            tags = await self.tag_repo.get_document_tags(doc_id) if doc_id else []
            document_date, effective_date, date_source = self._doc_dates(doc)

            results.append({
                "document_id": doc_id or 0,
                "chunk_id": item["chunk_id"],
                "title": doc.title if doc else None,
                "original_filename": doc.original_filename if doc else None,
                "text": item.get("text"),
                "score": item["score"],
                "tags": tags,
                "document_date": document_date,
                "effective_date": effective_date,
                "date_source": date_source,
                **(await self._doc_extras(doc)),
            })

        return results
