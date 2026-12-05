"""News pack — aggregates Andorra's press RSS feeds into normalized articles."""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

from ..core import http
from ..core.models import Article, Source

#: Confirmed, working RSS 2.0 feeds (verified live).
SOURCES: dict[str, Source] = {
    "bondia": Source(
        key="bondia",
        name="BonDia",
        url="https://www.bondia.ad/rss.xml",
        lang="ca",
    ),
    "diari": Source(
        key="diari",
        name="Diari d'Andorra",
        url="https://www.diariandorra.ad/rss/home.xml",
        lang="ca",
    ),
    "altaveu": Source(
        key="altaveu",
        name="Altaveu",
        url="https://www.altaveu.com/uploads/feeds/feed_altaveu_ca.xml",
        lang="ca",
    ),
    "poble": Source(
        key="poble",
        name="El Poble d'Andorra",
        url="https://www.pobleandorra.ad/rss",
        lang="ca",
    ),
    "periodic": Source(
        key="periodic",
        name="El Periòdic d'Andorra",
        url="https://elperiodic.ad/feed/",  # the www. host does not answer
        lang="ca",
    ),
    "veulliure": Source(
        key="veulliure",
        name="La Veu Lliure",
        url="https://laveulliure.ad/ca/rss.xml",  # /rss.xml only redirects here
        lang="ca",
    ),
}

#: Feeds whose <description> is not a summary (La Veu Lliure's Drupal teaser just
#: repeats the title, author and date), so it is dropped rather than passed on.
_NO_SUMMARY = frozenset({"veulliure"})

_TAG = re.compile(r"<[^>]+>")
_SPACE = re.compile(r"\s+")


def _text(item: ET.Element, tag: str) -> str:
    child = item.find(tag)
    if child is None or child.text is None:
        return ""
    return child.text.strip()


def _clean_summary(raw: str) -> str:
    """Turn a feed description into plain text (WordPress feeds embed HTML)."""
    return _SPACE.sub(" ", html.unescape(_TAG.sub(" ", raw))).strip()


def _parse_date(raw: str) -> tuple[str | None, float | None]:
    """Return ``(iso_string, epoch_seconds)`` from an RFC-822 date, or raw/None."""
    if not raw:
        return None, None
    try:
        dt = parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        return raw, None
    return dt.isoformat(), dt.timestamp()


def parse_feed(data: bytes, source: Source) -> list[Article]:
    """Parse an RSS 2.0 body into a list of :class:`Article` (pure function)."""
    root = ET.fromstring(data)
    articles: list[Article] = []
    for item in root.iter("item"):
        title = _text(item, "title")
        link = _text(item, "link")
        if not title or not link:
            continue
        published, ts = _parse_date(_text(item, "pubDate"))
        articles.append(
            Article(
                title=title,
                url=link,
                source=source.key,
                source_name=source.name,
                summary="" if source.key in _NO_SUMMARY else _clean_summary(_text(item, "description")),
                category=_text(item, "category") or None,
                published=published,
                published_ts=ts,
            )
        )
    return articles


def _resolve_sources(sources: list[str] | None) -> list[str]:
    if not sources:
        return list(SOURCES)
    resolved = []
    for key in sources:
        if key not in SOURCES:
            raise KeyError(f"unknown news source: {key!r}")
        resolved.append(key)
    return resolved


def latest(
    *,
    sources: list[str] | None = None,
    limit: int = 10,
    query: str | None = None,
    client: http.HttpClient | None = None,
    errors: list[str] | None = None,
) -> list[Article]:
    """Return the most recent articles across *sources*, newest first.

    A source that fails to fetch or parse is skipped, never fatal. If *errors*
    is given, the keys of the sources that were UNREACHABLE are appended to it,
    so a caller can tell "every feed is down" apart from "no recent news".
    """
    client = client or http.default_client
    collected: list[Article] = []
    for key in _resolve_sources(sources):
        source = SOURCES[key]
        try:
            data = client.get(source.url)
        except http.HttpError:
            if errors is not None:
                errors.append(key)
            continue
        try:
            collected.extend(parse_feed(data, source))
        except ET.ParseError:
            continue

    if query:
        needle = query.lower()
        collected = [
            a
            for a in collected
            if needle in a.title.lower() or needle in a.summary.lower()
        ]

    collected.sort(key=lambda a: a.published_ts or 0.0, reverse=True)
    return collected[: max(0, limit)]
