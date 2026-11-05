"""Turn free-form user search input into safe FTS5 queries.

User input is never passed to MATCH verbatim: every term is quoted, so
characters like ``-``, ``:`` or a bare ``AND`` cannot cause syntax errors.

Two queries are built from the same input:

- a *word* query for the ``unicode61`` index (whole words, with German and
  English stem prefixes, so ``Zeugnisse`` finds ``Zeugnis``);
- a *substring* query for the ``trigram`` indexes, so ``zeugnis`` finds
  ``Jahreszeugnis``. Trigram can only match terms of 3+ characters, so the
  substring query is omitted when any term is shorter.

Each term is also expanded with German spelling variants (``pruefung`` <->
``prüfung``, ``strasse`` <-> ``straße``).

Supported syntax: ``"exact phrase"``, ``-exclude`` / ``NOT exclude`` and
``a OR b``; everything else is an implicit AND.
"""

from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass, field

try:
    import snowballstemmer

    _STEMMERS = [snowballstemmer.stemmer("german"), snowballstemmer.stemmer("english")]
except ImportError:  # pragma: no cover - optional, search still works without stems
    _STEMMERS = []

# Shortest stem used as a prefix / substring; shorter stems match too much.
_MIN_STEM = 4
_TRIGRAM_MIN = 3

_TOKEN_RE = re.compile(r'(-?)"([^"]*)"?|(\S+)')
# Punctuation trimmed from the edges of bare words ("2024:" -> "2024").
_EDGE_PUNCT = "\"'`.,;:!?()[]{}<>*^+=~|\\/"

_TO_ASCII = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})


@dataclass
class Term:
    text: str
    phrase: bool = False

    @property
    def is_word(self) -> bool:
        return not self.phrase and bool(re.fullmatch(r"\w+", self.text))

    def variants(self) -> list[str]:
        """Spelling variants, original first."""
        return spelling_variants(self.text)

    def stems(self) -> list[str]:
        """Stems usable as prefixes, excluding ones equal to a variant."""
        if not self.is_word:
            return []
        variants = set(self.variants())
        out: list[str] = []
        for stemmer in _STEMMERS:
            stem = stemmer.stemWord(self.text)
            if len(stem) >= _MIN_STEM and stem not in variants and stem not in out:
                out.append(stem)
        return out


@dataclass
class ParsedQuery:
    """AND of OR-groups, minus excluded terms."""

    groups: list[list[Term]] = field(default_factory=list)
    excluded: list[Term] = field(default_factory=list)

    def is_empty(self) -> bool:
        return not self.groups

    def word_query(self) -> str | None:
        if self.is_empty():
            return None
        positive = " AND ".join(
            "(" + " OR ".join(_word_alternatives(t) for t in group) + ")"
            for group in self.groups
        )
        if not self.excluded:
            return positive
        negative = " OR ".join(_word_alternatives(t) for t in self.excluded)
        return f"({positive}) NOT ({negative})"

    def substring_query(self) -> str | None:
        if self.is_empty():
            return None
        terms = [t for group in self.groups for t in group] + self.excluded
        if any(len(t.text) < _TRIGRAM_MIN for t in terms):
            return None
        positive = " AND ".join(
            "(" + " OR ".join(_substring_alternatives(t) for t in group) + ")"
            for group in self.groups
        )
        if not self.excluded:
            return positive
        negative = " OR ".join(_substring_alternatives(t) for t in self.excluded)
        return f"({positive}) NOT ({negative})"

    def highlight_terms(self) -> tuple[list[str], list[str]]:
        """(substrings, word-start prefixes) to highlight in snippets."""
        subs: list[str] = []
        prefixes: list[str] = []
        for group in self.groups:
            for term in group:
                subs.extend(v for v in term.variants() if v not in subs)
                prefixes.extend(s for s in term.stems() if s not in prefixes)
        return subs, prefixes


def parse_query(raw: str) -> ParsedQuery:
    """Parse user input. Unknown syntax degrades to plain terms."""
    parsed = ParsedQuery()
    negate_next = False
    join_or = False

    for match in _TOKEN_RE.finditer(raw or ""):
        minus, phrase, bare = match.groups()
        if phrase is not None:
            text = " ".join(phrase.split()).lower()
            term = Term(text, phrase=True) if text else None
            negate = bool(minus) or negate_next
        else:
            if bare == "OR":
                join_or = bool(parsed.groups)
                continue
            if bare == "AND":
                continue
            if bare == "NOT":
                negate_next = True
                continue
            negate = negate_next
            if bare.startswith("-") and len(bare) > 1:
                negate, bare = True, bare[1:]
            text = bare.strip(_EDGE_PUNCT).replace('"', "").lower()
            term = Term(text, phrase=not re.fullmatch(r"\w+", text)) if text else None

        negate_next = False
        if term is None:
            join_or = False
            continue
        if negate:
            parsed.excluded.append(term)
        elif join_or:
            parsed.groups[-1].append(term)
        else:
            parsed.groups.append([term])
        join_or = False

    return parsed


def spelling_variants(text: str) -> list[str]:
    """German spelling variants of a lowercase term (at most a handful)."""
    out = [text]

    def add(value: str) -> None:
        if value and value not in out:
            out.append(value)

    add(text.translate(_TO_ASCII))
    umlauts = text.replace("ae", "ä").replace("oe", "ö").replace("ue", "ü")
    add(umlauts)
    add(text.replace("ss", "ß"))
    add(umlauts.replace("ss", "ß"))
    return out


def _quote(text: str) -> str:
    return '"' + text.replace('"', '""') + '"'


def _word_alternatives(term: Term) -> str:
    alts = [_quote(v) for v in term.variants()]
    alts += [_quote(s) + "*" for s in term.stems()]
    return alts[0] if len(alts) == 1 else "(" + " OR ".join(alts) + ")"


def _substring_alternatives(term: Term) -> str:
    alts = [_quote(v) for v in term.variants()]
    alts += [_quote(s) for s in term.stems()]
    return alts[0] if len(alts) == 1 else "(" + " OR ".join(alts) + ")"


# --- Snippets -------------------------------------------------------------


def _fold(text: str) -> str:
    """Lowercase and strip diacritics, keeping a 1:1 character mapping."""
    out = []
    for ch in text.lower():
        decomposed = unicodedata.normalize("NFD", ch)
        out.append(decomposed[0] if len(decomposed) > 1 else ch)
    return "".join(out)


def make_snippet(text: str, parsed: ParsedQuery, width: int = 240) -> str:
    """HTML-escaped excerpt of ``text`` around the first match, with <mark> tags.

    Safe to render unescaped: only the <mark> tags are markup.
    """
    subs, prefixes = parsed.highlight_terms()
    patterns = [re.escape(_fold(s)) for s in subs if s]
    patterns += [r"\b" + re.escape(_fold(p)) for p in prefixes]
    # Longest first so "jahreszeugnis" wins over "zeugnis" at the same position.
    patterns.sort(key=len, reverse=True)

    folded = _fold(text)
    spans: list[tuple[int, int]] = []
    if patterns:
        for m in re.finditer("|".join(patterns), folded):
            if m.end() > m.start():
                spans.append((m.start(), m.end()))

    first = spans[0][0] if spans else 0
    start = max(0, first - width // 3)
    if start:
        space = text.rfind(" ", 0, start)
        start = space + 1 if space != -1 and start - space < 30 else start
    end = min(len(text), start + width)
    if end < len(text):
        space = text.find(" ", end)
        end = space if space != -1 and space - end < 30 else end

    pieces = ["..." if start else ""]
    pos = start
    for s, e in spans:
        if e <= start or s >= end:
            continue
        s, e = max(s, start), min(e, end)
        if s < pos:
            continue
        pieces.append(html.escape(text[pos:s]))
        pieces.append("<mark>" + html.escape(text[s:e]) + "</mark>")
        pos = e
    pieces.append(html.escape(text[pos:end]))
    if end < len(text):
        pieces.append("...")
    return " ".join("".join(pieces).split())
