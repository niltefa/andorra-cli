"""RTVA (Andorra Difusió) — notícies de la ràdio-televisió pública d'Andorra.

Andorra Difusió, the country's public broadcaster, now publishes at
``www.rtva.ad`` (``andorradifusio.ad`` redirects there). The site is a
server-rendered Next.js app: every section page ships its article list as
structured JSON inside a ``<script id="__NEXT_DATA__">`` tag. This pack reads
that official payload and normalizes it to :class:`Article` — no private API, no
JavaScript execution, no invented data. When a title or link is missing the item
is dropped rather than guessed, so the answer is always honest.

Politeness: ``rtva.ad``'s ``robots.txt`` blocks AI *training* crawlers and the
``/api/``, ``/admin/`` and ``/mobile/`` paths, but explicitly welcomes fetches
triggered by a user ("Fetch triggered by a USER: let them pass"). This pack only
reads public section pages under ``/ca/noticies`` on demand, one page per
request, with the honest shared User-Agent — never ``/api/`` and never crawled.
"""
from __future__ import annotations

import datetime as _dt
import json
import re
from zoneinfo import ZoneInfo

from ..core import http
from ..core.models import Article

#: RTVA's TV/radio programming grid (server-rendered, like the news sections).
PROGRAMACIO_URL = "https://www.rtva.ad/ca/programacio"

_TZ = ZoneInfo("Europe/Andorra")

#: Words that mark a sports broadcast/show in the grid.
_ESPORT_RE = re.compile(
    r"\b(esport|futbol|b[àa]squet|partit|lliga|hoquei|rugbi|handbol|tennis|golf|"
    r"ciclis|esqu[íi]|moto|f[óo]rmula|nba|acb|morabanc|fc andorra|bc andorra|"
    r"volei|atletisme|nataci)\w*",
    re.I,
)

#: Canonical host (``andorradifusio.ad`` 301-redirects here).
BASE = "https://www.rtva.ad"

SOURCE_KEY = "rtva"
SOURCE_NAME = "RTVA (Andorra Difusió)"

#: News sections exposed under ``/ca/noticies/``. ``None`` means the front page
#: (all sections). Restricting to a known set keeps us off arbitrary paths.
CATEGORIES: frozenset[str] = frozenset(
    {"societat", "politica", "cultura", "economia", "esports"}
)

#: Aliases → the sections above, so callers can use everyday words.
_ALIAS: dict[str, str] = {
    "esport": "esports",
    "esports": "esports",
    "política": "politica",
    "economía": "economia",
    "societats": "societat",
}

_NEXT_RE = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S
)


def resolve_category(categoria: str | None) -> str | None:
    """Normalize a requested section, or ``None`` for the front page.

    Raises :class:`KeyError` for an unknown section, so a typo never silently
    returns unrelated content.
    """
    if categoria is None:
        return None
    key = categoria.strip().lower()
    if key in ("", "totes", "tot", "all", "noticies", "notícies"):
        return None
    key = _ALIAS.get(key, key)
    if key not in CATEGORIES:
        raise KeyError(f"unknown RTVA section: {categoria!r}")
    return key


def section_url(categoria: str | None) -> str:
    """The rtva.ad URL for a (resolved) section, or the news front page."""
    cat = resolve_category(categoria)
    if cat is None:
        return f"{BASE}/ca/noticies"
    if cat == "esports":
        return f"{BASE}/ca/esports"
    return f"{BASE}/ca/noticies/{cat}"


def _category_from_slug(slug: str) -> str | None:
    """The section a ``/noticies/<section>/…`` or ``/esports/…`` slug belongs to."""
    parts = [p for p in slug.split("/") if p]
    if not parts:
        return None
    if parts[0] == "noticies":
        return parts[1] if len(parts) > 1 else None
    return parts[0]


def _article_url(slug: str) -> str:
    """Absolute article URL from a payload ``slug`` (always under ``/ca``)."""
    tail = slug if slug.startswith("/") else "/" + slug
    return f"{BASE}/ca{tail}"


def _walk(node, out: list[dict], seen: set) -> None:
    """Collect every ``type == "article"`` dict in a nested JSON tree, once each."""
    if isinstance(node, list):
        for value in node:
            _walk(value, out, seen)
    elif isinstance(node, dict):
        if node.get("type") == "article":
            key = node.get("id_content")
            if key not in seen:
                seen.add(key)
                out.append(node)
        for value in node.values():
            _walk(value, out, seen)


def parse_articles(payload: bytes) -> list[Article]:
    """Parse a section page's ``__NEXT_DATA__`` into Articles (pure function).

    Live-channel blocks (``type`` ``channel_*``) and any item missing a title or
    slug are skipped. RTVA's payload carries no reliable publish date, so
    ``published`` is left ``None`` rather than fabricated.
    """
    text = payload.decode("utf-8", errors="replace")
    match = _NEXT_RE.search(text)
    if match is None:
        return []
    try:
        data = json.loads(match.group(1))
    except (ValueError, TypeError):
        return []
    page = (((data or {}).get("props") or {}).get("pageProps") or {}).get("page")
    if not page:
        return []
    raw: list[dict] = []
    _walk(page, raw, set())
    articles: list[Article] = []
    for item in raw:
        slug = (item.get("slug") or "").strip()
        title = (item.get("title") or "").strip()
        if not slug or not title:
            continue
        articles.append(
            Article(
                title=title,
                url=_article_url(slug),
                source=SOURCE_KEY,
                source_name=SOURCE_NAME,
                summary=(item.get("shorttitle") or "").strip(),
                category=_category_from_slug(slug),
                published=None,
                published_ts=None,
            )
        )
    return articles


def _local(raw: str) -> _dt.datetime | None:
    """Parse RTVA's ``'YYYY-MM-DD HH:MM:SS +0000 UTC'`` into Andorra local time."""
    text = (raw or "").replace(" UTC", "").strip()
    try:
        parsed = _dt.datetime.strptime(text, "%Y-%m-%d %H:%M:%S %z")
    except (ValueError, TypeError):
        return None
    return parsed.astimezone(_TZ)


def _is_esport(item: dict) -> bool:
    return bool(_ESPORT_RE.search(f"{item.get('title', '')} {item.get('subtitle', '')}"))


def parse_programacio(payload: bytes, *, nomes_esports: bool = False) -> list[dict]:
    """Parse the programming grid's ``__NEXT_DATA__`` into timed entries (pure).

    Each entry is ``{titol, subtitol, inici, fi, esport, url}`` with times in
    Andorra local time. Channel placeholders (the live-stream tiles) are dropped;
    with *nomes_esports* only sports broadcasts/shows are kept.
    """
    text = payload.decode("utf-8", errors="replace")
    match = _NEXT_RE.search(text)
    if match is None:
        return []
    try:
        data = json.loads(match.group(1))
    except (ValueError, TypeError):
        return []
    page = (((data or {}).get("props") or {}).get("pageProps") or {}).get("page")
    if not page:
        return []

    raw: list[dict] = []
    seen: set = set()

    def walk(node) -> None:
        if isinstance(node, list):
            for value in node:
                walk(value)
        elif isinstance(node, dict):
            if (
                node.get("start_date_time")
                and node.get("title")
                and node.get("type") not in ("channel_video", "channel_audio")
            ):
                key = (node.get("show_schedule_id"), node.get("start_date_time"), node.get("title"))
                if key not in seen:
                    seen.add(key)
                    raw.append(node)
            for value in node.values():
                walk(value)

    walk(page)
    progs: list[dict] = []
    for item in raw:
        if nomes_esports and not _is_esport(item):
            continue
        start = _local(item.get("start_date_time"))
        end = _local(item.get("end_date_time"))
        slug = (item.get("content_slug") or "").strip()
        url = None
        if slug:
            url = _article_url(slug)
        progs.append(
            {
                "titol": (item.get("title") or "").strip(),
                "subtitol": (item.get("subtitle") or "").strip(),
                "inici": start.strftime("%Y-%m-%d %H:%M") if start else None,
                "fi": end.strftime("%H:%M") if end else None,
                "esport": _is_esport(item),
                "url": url,
            }
        )
    progs.sort(key=lambda p: p["inici"] or "")
    return progs


def programacio(
    *,
    nomes_esports: bool = False,
    limit: int = 60,
    client: http.HttpClient | None = None,
) -> list[dict]:
    """RTVA's TV/radio programming grid, live. Set *nomes_esports* for sports only."""
    client = client or http.default_client
    data = client.get(PROGRAMACIO_URL)
    progs = parse_programacio(data, nomes_esports=nomes_esports)
    return progs[: max(0, limit)]


def noticies(
    *,
    categoria: str | None = None,
    limit: int = 20,
    query: str | None = None,
    client: http.HttpClient | None = None,
) -> list[Article]:
    """Latest RTVA (Andorra Difusió) headlines, optionally filtered.

    *categoria* is one of :data:`CATEGORIES` (or ``None`` for all sections);
    *query* keeps only articles whose title or summary contains the term.
    """
    client = client or http.default_client
    data = client.get(section_url(categoria))
    articles = parse_articles(data)
    if query:
        needle = query.lower()
        articles = [
            a
            for a in articles
            if needle in a.title.lower() or needle in a.summary.lower()
        ]
    return articles[: max(0, limit)]
