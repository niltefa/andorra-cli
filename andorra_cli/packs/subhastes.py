"""Auctions pack — auction edicts (subhastes) from the BOPA.

Auction notices (judicial auctions by the Saig, plus public-tender notices) are
published in the Official Gazette. There is no dedicated auction feed, so
:func:`actives` reads them from the BOPA full-text index (``openbopa.org``, the
same official-document source :mod:`andorra_cli.packs.bopa` uses): every row
carries the official ``bopa.ad`` document URL, so nothing is invented. The
normalized :class:`Auction` model and the row mapper are stable and tested here.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..core import http

#: Human-facing reference surface for auction edicts (the official gazette).
OFFICIAL_URL = "https://www.bopa.ad/"

#: The Saig's organism key in openbopa (judicial enforcement auctions).
SAIG_ORGANISM = "16. Saig"


def classify(title: str, organism: str = "") -> str | None:
    """Tell a judicial auction (Saig) apart from a public tender, by its words."""
    text = f"{title} {organism}".lower()
    if "subhasta" in text:
        return "subhasta judicial"
    if any(word in text for word in ("concurs", "licitació", "licitacio", "contractar")):
        return "concurs/licitació"
    return None


@dataclass(frozen=True, slots=True)
class Auction:
    title: str
    url: str
    reference: str | None = None
    amount_eur: float | None = None
    deadline: str | None = None
    summary: str = ""
    kind: str | None = None  # "subhasta judicial" | "concurs/licitació" | None
    doc_id: str | None = None  # openbopa id → read the full edict with bopa_document

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "url": self.url,
            "reference": self.reference,
            "amount_eur": self.amount_eur,
            "deadline": self.deadline,
            "summary": self.summary,
            "kind": self.kind,
            "doc_id": self.doc_id,
        }


def _to_float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_rows(rows: list[dict]) -> list[Auction]:
    """Map already-extracted auction rows into :class:`Auction` objects.

    A row is a dict with any of: ``title``, ``url``, ``reference``, ``amount``,
    ``deadline``, ``summary``. Rows without a title are skipped.
    """
    auctions: list[Auction] = []
    for row in rows:
        title = (row.get("title") or "").strip()
        if not title:
            continue
        auctions.append(
            Auction(
                title=title,
                url=(row.get("url") or OFFICIAL_URL).strip(),
                reference=row.get("reference"),
                amount_eur=_to_float(row.get("amount")),
                deadline=row.get("deadline"),
                summary=(row.get("summary") or "").strip(),
                kind=row.get("kind"),
                doc_id=row.get("doc_id"),
            )
        )
    return auctions


def _from_bopa(doc: dict) -> dict:
    """Map an openbopa document (via :mod:`bopa`) into an auction row."""
    year, number = doc.get("year"), doc.get("number")
    reference = f"BOPA {year}/{number}" if year and number else None
    title = doc.get("title", "")
    return {
        "title": title,
        "url": doc.get("url") or OFFICIAL_URL,
        "reference": reference,
        "deadline": doc.get("date") or None,
        "summary": doc.get("snippet", ""),
        "kind": classify(title, doc.get("organism", "")),
        "doc_id": doc.get("id") or None,
    }


def actives(
    query: str = "subhasta",
    *,
    size: int = 15,
    only_saig: bool = False,
    client: http.HttpClient | None = None,
) -> dict:
    """Recent BOPA edicts matching an auction term, with their official URLs.

    Covers judicial auctions (Saig) and public-tender notices alike; each row's
    ``kind`` classifies it and ``doc_id`` lets the caller read the full edict with
    ``bopa_document``. Set *only_saig* to restrict to the Saig's judicial auctions.

    Returns ``{disponible, auctions, font_oficial}``. When the BOPA index is down,
    ``disponible`` is ``False`` and ``auctions`` is empty — the caller degrades
    gracefully instead of crashing.
    """
    from . import bopa

    organism = SAIG_ORGANISM if only_saig else None
    result = bopa.search(query, size=size, organism=organism, client=client)
    auctions = parse_rows([_from_bopa(doc) for doc in result.get("documents", [])])
    return {
        "disponible": result.get("disponible", True),
        "auctions": auctions,
        "font_oficial": OFFICIAL_URL,
    }
