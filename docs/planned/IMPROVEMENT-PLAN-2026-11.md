# Improvement Plan — Search, Local Models, UX (Nov 2026)

Review of the current `main` (a063293). Goal: make retrieval work for a German-heavy
personal archive, take advantage of newer local models, and fix the UX rough edges.

---

## 1. Findings

### 1.1 Why "zeugnis" does not find "Jahreszeugnis" (verified)

`chunks_fts` is created with `tokenize='porter unicode61'`
([database.py:68](../../src/mymemex/storage/database.py)). That tokenizer:

- matches **whole tokens only**; `Jahreszeugnis` is one token, so `zeugnis` never hits it
  (and `zeugnis*` is a *prefix* query, which does not help with a suffix);
- applies the **English** Porter stemmer: `Zeugnisse` does not match `Zeugnis`;
- does not fold umlauts to their transliteration: `pruefung` does not match `Prüfung`.

Reproduced with SQLite 3.53 in memory:

| query       | porter unicode61 | trigram |
|-------------|------------------|---------|
| `zeugnis`   | 1 (misses Jahreszeugnis) | **2** |
| `prüfung` vs. `Prüfungsergebnis` | 0 | **1** |
| `Zeugnisse` | 0 | 0 (needs stemming / query expansion) |

Semantic search does not rescue this today: it is **off by default**
(`semantic_search_enabled: False`), and the default `nomic-embed-text` is English-centric.

### 1.2 Other retrieval defects

1. **Raw user input goes straight into `MATCH`.** `steuer-bescheid`, `2024:` or `AND`
   raise FTS5 syntax errors (verified). Hyphenated German words are common.
2. **Only chunk text is indexed.** Title, filename, tags, category, extracted fields
   (sender, amounts, dates) are not in FTS, so searching for a sender name that only
   the LLM extracted finds nothing.
3. **No query/document prefixes for embeddings.** `nomic-embed-text` expects
   `search_query:` / `search_document:`; every modern retriever (incl. pplx-embed-v2)
   has separate query/document encoding. We embed both the same way → silent quality loss.
4. **Results are per chunk, not per document.** One document can fill the whole page;
   hybrid search has no pagination; keyword search has no filters (tag, date, type).
5. **Embedding is sequential, one HTTP request per chunk** (`embed_batch` loops);
   `embedding_batch_size` is unused. Both Ollama `/api/embed` and OpenAI `/v1/embeddings`
   accept arrays.
6. **No reranking step**; RRF weights are fixed (0.3 keyword).
7. **Changing the embedding model silently corrupts the index**: the Chroma collection
   is always `documents`, with no record of which model/dimension produced it.

### 1.3 Security / correctness issues spotted along the way

- **Stored XSS:** `search.html` renders `{{ r.snippet|safe }}`. The snippet is raw OCR/PDF
  text with `<mark>` inserted by SQLite, so a document containing `<script>` or
  `<img onerror=…>` executes in the UI. Escape the text and re-insert `<mark>` safely
  (use sentinel markers in `snippet()` and replace after `escape()`).
- Pagination links interpolate `query` unencoded (`?q={{ query }}`) — `&`, `#`, `+` break
  links; use `|urlencode`.
- Document list "Date" column shows `ingested_at`, while search now uses `document_date`.

### 1.4 pplx-embed-v2 — what it actually is

Checked the Hugging Face cards (`perplexity-ai/pplx-embed-v2-*`; the bare
`pplx-embed-v2` repo does not exist). Important correction to the premise:
**it does not turn images into text.** It embeds page images *directly* into the same
vector space as text queries (visual document retrieval, ViDoRe-style). It cannot replace
OCR for keyword search, extraction or the LLM pipeline — those still need text.

| Variant | Size | Output | Notes |
|---|---|---|---|
| `pplx-embed-v2-context-0.6b` | 0.6B | 1024-d per chunk, int8-native | Contextual chunk embeddings (chunk sees whole doc), `encode_images()` splits a page into horizontal bands; shares space with 9B's 1024-d prefix |
| `pplx-embed-v2-context-9b` | 9B | MRL, 1024-d prefix compatible | MIT |
| `pplx-embed-v2-late-0.6b` / `-9b` | 340M / 7.4B active | 128-d **per token** (ColBERT, MaxSim) | MIT, sentence-transformers ≥ 6; ViDoRe v3 nDCG@10 62.3 / 65.2 |

Constraints relevant to us:
- Needs `transformers>=5.4` + `trust_remote_code` (context) or sentence-transformers ≥ 6
  (late). **Not servable via Ollama/LM Studio's embeddings endpoint today** → we'd need
  an in-process or sidecar embedder.
- Context variant wants **non-overlapping** chunks (our chunker overlaps) and separate
  `encode_queries` vs `encode`.
- Late-interaction needs a multi-vector index; ChromaDB doesn't do MaxSim natively.
- 0.6B is CPU-viable but slow for page images; a GPU makes it comfortable.

**Recommendation:** adopt `pplx-embed-v2-context-0.6b` as an *optional* embedding backend
(text chunks + page images, one 1024-d vector each, fits ChromaDB unchanged). Skip the
late-interaction variant for now — the storage/ANN cost isn't worth it at personal-archive
scale until the basics below are done.

### 1.5 Where vision actually helps: OCR

The real "vision → text" upgrade is replacing/augmenting Tesseract with a **local vision
LLM** (VLM). Tesseract is weak on phone photos, tables, stamps and handwriting, which is
much of a personal archive. The current `LLMClient` has no image input at all.
Candidates to benchmark on our own fixtures (all run in Ollama/LM Studio): Qwen-VL family,
Gemma 3 (the private deploy already runs `gemma3:12b`, which is multimodal), olmOCR-style
OCR-tuned models. Output Markdown, which also improves chunking (tables, headings).

---

## 2. Plan

Ordered by value / effort. Each phase is shippable on its own.

### Phase 1 — Fix keyword search (small, high impact)

> **Status:** implemented (`storage/fts_query.py`, `_ensure_fts` in `storage/database.py`,
> `tests/test_fts_search.py`). The eval harness (Phase 5) is still open.

1. **Add a trigram FTS table** next to the existing one:
   `chunks_fts_tri USING fts5(text, tokenize='trigram remove_diacritics 1')`
   (SQLite ≥ 3.45 for `remove_diacritics` on trigram; we're on 3.53). Keep the word index
   for ranking/snippets; use trigram for substring recall. Query strategy:
   - word-index match → ranked first;
   - trigram match for terms ≥ 3 chars → appended / fused via RRF.
   Migration: create table + triggers, `INSERT INTO chunks_fts_tri(chunks_fts_tri) VALUES('rebuild')`.
2. **Switch the word index tokenizer** to `unicode61 remove_diacritics 2` (drop English
   Porter) and normalise `ä→ae, ö→oe, ü→ue, ß→ss` on both index and query side so
   `pruefung` == `prüfung`.
3. **Query sanitiser:** parse user input into terms/phrases, quote each term
   (`"steuer-bescheid"`), keep explicit `"phrases"`, `OR`, `-exclude`; never pass raw
   input to `MATCH`. Add tests for hyphens, colons, bare operators, quotes.
4. **German plural/compound recall:** light query expansion with a German stemmer
   (Snowball `german` via `PyStemmer`, already a tiny dependency) — search
   `zeugnis OR zeugnisse` style variants; trigram covers the compound case.
5. **Index metadata:** add a `documents_fts` (title, filename, tags, category, extracted
   sender/fields) and boost document hits from it.
6. Fix the **XSS** in snippets and **urlencode** pagination (1.3) — do this first.

Acceptance: tests where `zeugnis` finds `Jahreszeugnis`, `pruefung` finds `Prüfung`,
`steuer-bescheid` doesn't error, sender-only match finds the document.

### Phase 2 — Better semantic search with current infrastructure

1. Turn semantic/hybrid **on by default** when an embedding model is reachable; make
   Hybrid the default mode in the UI.
2. **Multilingual default embedding model**: replace `nomic-embed-text` with a multilingual
   one available in Ollama/LM Studio (e.g. `bge-m3` or `qwen3-embedding:0.6b`) — benchmark
   on a small German query set (see Phase 5).
3. **Query/document prefixes** configurable per model (`query_prefix`, `document_prefix`).
4. **Batch embedding** (`/api/embed` with `input: [...]`, `/v1/embeddings` arrays), honour
   `embedding_batch_size`.
5. **Index versioning:** store `{model, dimension, prefix scheme}` in Chroma collection
   metadata / a settings row; collection name derived from model; admin "Re-embed all"
   action with progress in the queue page.
6. **Embed a document header** (title + type + date + sender) as an extra chunk per
   document so "Zeugnis 2023 Lisa" can match on metadata semantically.
7. **Group results by document** (best chunk + "n more matches"), add pagination to hybrid.
8. Optional **reranker** (e.g. a small multilingual cross-encoder / `bge-reranker-v2-m3`)
   on the top 30 — behind a config flag.

### Phase 3 — Vision OCR

1. Extend `LLMClient` with `generate(..., images=[...])` for Ollama (`images` base64),
   OpenAI-compatible (`image_url` content parts) and Anthropic.
2. New `ocr.engine: tesseract | vlm | auto`. `auto` = PDF text layer → else VLM →
   fallback Tesseract. Prompt the VLM for faithful Markdown transcription (no
   summarising), page by page; store per-page text as today.
3. Quality gate: if Tesseract confidence < threshold or text is very short for the page
   area, re-run with VLM ("escalate on low confidence") — keeps cost down on CPU boxes.
4. Make the chunker Markdown-aware (split on headings/tables); keep page numbers.
5. Reprocess action "Re-OCR with vision model" per document / bulk.

### Phase 4 — Visual retrieval with pplx-embed-v2 (optional backend)

1. Add `ai.embedding_provider: ollama | openai | local_pplx` where `local_pplx` loads
   `pplx-embed-v2-context-0.6b` via transformers in a worker (or a tiny sidecar container
   exposing `/embed`, `/embed_queries`, `/embed_images` so the main image stays slim).
2. Text path: non-overlapping chunks, contextual `encode(doc_chunks)` per document,
   `encode_queries` for queries.
3. Image path: render each page (already done for OCR) → `encode_images(chunks=8)` →
   store each band as a vector with `{document_id, page, band, kind: "image"}`; page score =
   max over bands. Fuse with text vectors via RRF.
4. Benefits: finds pages where OCR failed (stamps, photos, forms, charts); UI can show the
   page thumbnail as the hit.
5. Benchmark against Phase 2 on the eval set before making it a default anywhere.

### Phase 5 — Retrieval evaluation harness (do alongside Phase 1)

- `tests/eval/queries.yaml`: ~50 real queries (German + English) with expected document
  IDs from the private archive (kept out of git) plus synthetic fixtures in git.
- `mymemex eval search` → recall@5/10, MRR per mode (keyword, trigram, hybrid, +rerank,
  pplx). Every model/tokenizer change gets a number instead of a feeling.

### Phase 6 — UX

Search
1. Single search box in the **header** on every page (`/` shortcut), live results via
   htmx as you type (debounced), Hybrid default; hide "mode" behind an "Advanced" toggle.
2. **Filters on search**: tag, document type/category, date range, sender; facet counts.
3. Result cards: thumbnail of the matching page, title, type, document date, sender,
   highlighted snippet, "n more matches in this document"; drop raw "Score".
4. Clicking a result opens the document **at the matching page** with the term highlighted
   (`#page=N` for PDF iframe; highlight in the content panel).
5. Helpful empty states: "No results for *zeugnis*. Did you mean …?" / suggest Hybrid.
6. Ask mode (later): "Wie hoch war die Steuererstattung 2024?" → answer with citations,
   reusing the MCP tools server-side with the configured local LLM.

Documents list
7. Show `document_date` (fallback chain as in search), sender, type; sortable columns.
8. Card/grid view with thumbnails as an alternative to the table.
9. Bulk actions via a single API call with progress; replace `confirm()` with the
   existing modal style; undo window for delete.
10. Status badges for in-progress documents auto-refresh (htmx polling) instead of reload.

Document page
11. Side-by-side: page viewer left, extracted fields + tags right; editable extracted
    fields (correct the LLM, feeds future prompts as examples).
12. "Similar documents" (vector neighbours) and "same sender" links.

General
13. Mobile layout pass (table overflow, header nav).
14. German UI localisation (Jinja `gettext`), since the archive and user are German-heavy.
15. Upload: drag & drop multiple files, camera capture on mobile, show processing progress.

---

## 3. Suggested order

1. XSS + urlencode fix (hours).
2. Phase 1 trigram + sanitiser + umlaut folding, with the eval harness skeleton (1–2 days).
3. Phase 2 items 1–5 (multilingual model, prefixes, batching, index versioning).
4. Phase 6 search UX (header search, filters, grouped results, jump-to-page).
5. Phase 3 vision OCR.
6. Phase 4 pplx-embed-v2 backend, gated on eval results.
