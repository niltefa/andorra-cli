"""BOPA pack — full-text search over the Official Gazette (via openbopa.org).

openbopa.org (FreeBOPA) indexes ~65 000 BOPA documents with full-text search,
facets (organism, topic, year) and match highlights. It is the retrieval layer
of a BOPA RAG: the agent searches, gets ranked documents with snippets and the
official document URL, and answers with citations — no local re-indexing needed
(leveraging an existing search index is the efficient choice).
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass
from urllib.parse import quote, urlencode

from ..core import http

API_URL = "https://openbopa.org/api/search"
DOC_URL = "https://openbopa.org/api/documents/"
#: The official gazette, where the resident can always read the BOPA by hand when
#: the full-text index is unreachable.
OFICIAL_URL = "https://www.bopa.ad/"
#: The official site's own search page; its ``search`` parameter pre-fills the query.
CERCA_OFICIAL_URL = OFICIAL_URL + "Documents?search="
_TAG_RE = re.compile(r"<[^>]+>")


@dataclass(frozen=True, slots=True)
class BopaDoc:
    title: str
    organism: str
    topic: str
    date: str
    year: int | None
    number: int | None
    url: str
    snippet: str
    doc_id: str
    id: str = ""

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "organism": self.organism,
            "topic": self.topic,
            "date": self.date,
            "year": self.year,
            "number": self.number,
            "url": self.url,
            "snippet": self.snippet,
            "doc_id": self.doc_id,
            "id": self.id,
        }


def _clean(text: str) -> str:
    return " ".join(html.unescape(_TAG_RE.sub(" ", text or "")).split())


def _doc_date(item: dict) -> str:
    raw = item.get("article_date") or item.get("published_at") or ""
    return raw[:10]


def _facet(facets: dict, name: str) -> list[dict]:
    return [
        {"key": entry.get("key"), "count": entry.get("doc_count")}
        for entry in facets.get(name, [])[:10]
    ]


def parse_results(payload: dict) -> dict:
    """Parse an openbopa search payload into documents + facets (pure)."""
    docs: list[dict] = []
    for item in payload.get("items", []):
        highlights = item.get("highlights") or []
        snippet = _clean(" … ".join(highlights)) if highlights else ""
        docs.append(
            BopaDoc(
                title=_clean(item.get("title", "")),
                organism=item.get("organism", ""),
                topic=item.get("topic", ""),
                date=_doc_date(item),
                year=item.get("year"),
                number=item.get("number"),
                url=item.get("url", ""),
                snippet=snippet[:400],
                doc_id=item.get("document_id", ""),
                id=item.get("id", ""),
            ).to_dict()
        )
    facets = payload.get("facets", {})
    return {
        "total": payload.get("total", 0),
        "documents": docs,
        "facets": {
            "organisms": _facet(facets, "organisms"),
            "topics": _facet(facets, "topics"),
            "years": _facet(facets, "years"),
        },
    }


def cerca_oficial_url(query: str) -> str:
    """Link to the same search on bopa.ad: one tap opens the official results."""
    return CERCA_OFICIAL_URL + quote(query, safe="")


def _unavailable(query: str | None = None) -> dict:
    """A graceful, honest result when the BOPA full-text index is unreachable.

    Same shape as a normal search (empty), plus ``disponible: False`` and the
    official gazette link, so the caller degrades cleanly instead of raising.
    With a query, ``cerca_oficial`` links to that same search on bopa.ad.
    """
    if query:
        return {
            **_unavailable(),
            "nota": (
                "El cercador de text complet del BOPA (openbopa.org) no està disponible "
                "ara mateix. Obre la mateixa cerca al BOPA oficial (bopa.ad)."
            ),
            "cerca_oficial": cerca_oficial_url(query),
        }
    return {
        "disponible": False,
        "total": 0,
        "documents": [],
        "facets": {"organisms": [], "topics": [], "years": []},
        "nota": (
            "El cercador de text complet del BOPA (openbopa.org) no està disponible "
            "ara mateix. Consulta el BOPA oficial directament a bopa.ad."
        ),
        "font_oficial": OFICIAL_URL,
    }


def search(
    query: str | None = None,
    *,
    year: int | None = None,
    organism: str | None = None,
    topic: str | None = None,
    size: int = 10,
    page: int = 1,
    client: http.HttpClient | None = None,
) -> dict:
    """Full-text search of the BOPA, with optional year/organism/topic filters.

    If the index is unreachable, returns :func:`_unavailable` (``disponible: False``)
    rather than raising, so callers degrade gracefully.
    """
    client = client or http.default_client
    params: dict = {"size": max(1, min(size, 30)), "page": max(1, page)}
    if query:
        params["q"] = query
    if year:
        params["year"] = year
    if organism:
        params["organism"] = organism
    if topic:
        params["topic"] = topic
    try:
        result = parse_results(client.get_json(API_URL + "?" + urlencode(params)))
    except http.HttpError:
        return _unavailable(query)
    result["disponible"] = True
    return result


def latest(*, size: int = 10, client: http.HttpClient | None = None) -> dict:
    """Most recent BOPA documents (no query)."""
    return search(size=size, client=client)


def parse_document(payload: dict) -> dict:
    """Parse an openbopa document-detail payload into a normalized dict (pure).

    Carries the **full plain text** of the edict and the official PDF asset, so
    the agent can read or cite the whole document — not just a search snippet.
    """
    doc = payload.get("document") or {}
    pdf_url, pages = "", None
    for asset in payload.get("assets") or []:
        if (asset.get("mime") or "").endswith("pdf"):
            pdf_url = asset.get("url", "")
            pages = asset.get("pages")
            break
    return {
        "id": doc.get("id", ""),
        "doc_id": doc.get("id", "").split("-", 2)[-1],
        "title": _clean(doc.get("title", "")),
        "organism": doc.get("organism", ""),
        "topic": doc.get("topic", ""),
        "date": (doc.get("article_date") or doc.get("published_at") or "")[:10],
        "year": doc.get("year"),
        "number": doc.get("number"),
        "url": doc.get("url", ""),
        "text": doc.get("text") or "",
        "pdf_url": pdf_url,
        "pages": pages,
    }


def document(doc_id: str, *, client: http.HttpClient | None = None) -> dict | None:
    """Fetch one BOPA document by its openbopa id (e.g. ``2026-111-CSC_...``).

    Returns the full-text document (plus the official PDF link) or ``None`` when
    the id is empty or the document is not found.
    """
    ident = (doc_id or "").strip()
    if not ident:
        return None
    client = client or http.default_client
    try:
        payload = client.get_json(DOC_URL + quote(ident, safe="-_"))
    except http.HttpError:
        return None
    if not payload.get("document"):
        return None
    return parse_document(payload)
