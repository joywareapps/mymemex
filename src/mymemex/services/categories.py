"""Display groups for document categories.

Documents get ``category`` from two places with different vocabularies: the
classifier stores a document type (``invoice``, ``tax_return`` …) and the
extractor stores a broad category (``tax``, ``financial`` …). The UI shows one
pictogram per group, so both vocabularies map onto the same groups here.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CategoryGroup:
    key: str
    label: str
    icon: str  # id of an SVG <symbol> in web/templates/_pictograms.html
    raw: tuple[str, ...]  # stored category values that belong to this group


GROUPS: tuple[CategoryGroup, ...] = (
    CategoryGroup("insurance", "Insurance", "shield", ("insurance_policy", "insurance")),
    CategoryGroup("invoice", "Invoices & receipts", "bill", ("invoice", "receipt")),
    CategoryGroup("tax", "Tax", "tax", ("tax_return", "tax")),
    CategoryGroup("health", "Health", "health", ("medical_record", "medical")),
    CategoryGroup("contract", "Contracts", "contract", ("contract", "legal")),
    CategoryGroup("home", "Home & utilities", "home", ("utility_bill", "utility")),
    CategoryGroup("bank", "Bank", "bank", ("bank_statement", "financial")),
    CategoryGroup("vehicle", "Vehicle", "car", ("vehicle_document", "vehicle", "car")),
    CategoryGroup("work", "Work", "work", ("work",)),
)
OTHER = CategoryGroup("other", "Other", "doc", ())

_BY_KEY = {g.key: g for g in (*GROUPS, OTHER)}
_BY_RAW = {raw: g for g in GROUPS for raw in g.raw}
KNOWN_RAW: tuple[str, ...] = tuple(_BY_RAW)


def group_for(category: str | None) -> CategoryGroup:
    """Group for a stored category value; unknown or empty values are Other."""
    return _BY_RAW.get((category or "").strip().lower(), OTHER)


def group_by_key(key: str | None) -> CategoryGroup | None:
    return _BY_KEY.get(key or "")


def all_groups() -> tuple[CategoryGroup, ...]:
    return (*GROUPS, OTHER)
