"""Events pack — the cultural agenda of Andorra.

Two complementary sources:

* **agenda.ad RSS** — the official-style cultural agenda, a clean open feed
  fetched live (this week + today).
* **eventlab cache** — a JSON cache produced out-of-process by a headless browser
  that renders ``eventlab.ad`` (a JS aggregator of agenda.ad, Andorra Turisme,
  cinemes, hotels, comuns, the football federation…) for the next days. The core
  stays stdlib-only: it merely *reads* that JSON file; a separate Node renderer
  (run on a schedule) writes it. Because many Andorran venues only publish events
  through JS apps, this is how we broaden coverage honestly — reading the rendered
  public page, never a private backend, and never inventing an event.
"""
from __future__ import annotations

import html
import json
import os
import re
import xml.etree.ElementTree as ET

from ..core import http
from ..core.models import Event, Source

#: Where the headless-browser renderer writes its JSON cache. Overridable so tests
#: (and other deployments) can point elsewhere; missing/stale cache is handled
#: gracefully (we simply fall back to the live RSS).
CACHE_PATH = os.environ.get(
    "ANDORRA_AGENDA_CACHE",
    os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "var", "agenda_eventlab.json"),
)

#: Live RSS feeds published by agenda.ad (the official-style cultural agenda).
SOURCES: dict[str, Source] = {
    "setmana": Source(
        key="setmana",
        name="Agenda.ad — aquesta setmana",
        url="https://www.agenda.ad/rss/que-fem-aquesta-setmana",
        lang="ca",
    ),
    "avui": Source(
        key="avui",
        name="Agenda.ad — avui",
        url="https://www.agenda.ad/rss/que-fem-avui",
        lang="ca",
    ),
}

#: The seven parishes of Andorra (used to tag an event's location).
PARISHES: frozenset[str] = frozenset(
    {
        "Canillo",
        "Encamp",
        "Ordino",
        "La Massana",
        "Andorra la Vella",
        "Sant Julià de Lòria",
        "Escaldes-Engordany",
    }
)

_TAG_RE = re.compile(r"<[^>]+>")
_BOLD_RE = re.compile(r"<b>(.*?)</b>", re.IGNORECASE | re.DOTALL)


def _text(item: ET.Element, tag: str) -> str:
    child = item.find(tag)
    if child is None or child.text is None:
        return ""
    return child.text.strip()


def _clean(raw: str) -> str:
    """Strip HTML tags and unescape entities into a single clean line."""
    return " ".join(html.unescape(_TAG_RE.sub(" ", raw or "")).split())


def _extract(raw: str) -> tuple[str | None, str | None]:
    """Pull ``(date_text, location)`` out of an agenda.ad description blob.

    The feed encodes the date in the first ``<b>...</b>`` and the location in the
    text segment that follows the first line break. Both are best-effort.
    """
    date_text = None
    match = _BOLD_RE.search(raw)
    if match:
        date_text = _clean(match.group(1)) or None

    segments = [s for s in re.split(r"<br\s*/?>", raw, flags=re.IGNORECASE)]
    location = None
    for segment in segments[1:]:
        candidate = _clean(_BOLD_RE.sub("", segment))
        if candidate:
            location = candidate
            break
    return date_text, location


def parse_feed(data: bytes, source: Source) -> list[Event]:
    """Parse an agenda.ad RSS body into :class:`Event` objects (pure)."""
    root = ET.fromstring(data)
    events: list[Event] = []
    for item in root.iter("item"):
        title = html.unescape(_text(item, "title"))
        link = _text(item, "link")
        if not title or not link:
            continue
        description = _text(item, "description")
        start, location = _extract(description)
        parish = location if location in PARISHES else None
        summary = _clean(description)
        events.append(
            Event(
                title=title,
                url=link,
                source=source.key,
                start=start,
                location=location,
                parish=parish,
                summary=summary[:300],
                category=_text(item, "category") or None,
            )
        )
    return events


def _parish_in(text: str | None) -> str | None:
    """The Andorran parish named anywhere in *text* (e.g. a venue address), if any."""
    if not text:
        return None
    low = text.lower()
    for parish in PARISHES:
        if parish.lower() in low:
            return parish
    return None


def parse_cache(payload: dict) -> list[Event]:
    """Turn the renderer's JSON cache into :class:`Event` objects (pure).

    Skips entries without a title or URL, derives the parish from the venue text,
    and joins the date and time into ``start``. The origin (agenda-ad, cinemesilla,
    faf-ad…) is kept as the category so the user can see where it came from.
    """
    events: list[Event] = []
    for item in payload.get("esdeveniments", []):
        title = (item.get("titol") or "").strip()
        url = (item.get("url") or "").strip()
        if not title or not url:
            continue
        location = item.get("lloc") or None
        date = item.get("data") or None
        hora = item.get("hora") or None
        if date and hora:
            start = f"{date} {hora}"
        else:
            start = date or hora
        events.append(
            Event(
                title=title,
                url=url,
                source="eventlab",
                start=start,
                location=location,
                parish=_parish_in(location),
                summary="",
                category=item.get("origen") or None,
            )
        )
    return events


def load_cache(path: str | None = CACHE_PATH) -> list[Event]:
    """Read the renderer's JSON cache into events; ``[]`` if absent/unreadable.

    Never raises: a missing, empty or malformed cache just yields no extra events,
    so the live RSS still works on its own.
    """
    if not path:
        return []
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return []
    return parse_cache(payload)


def _resolve_sources(sources: list[str] | None) -> list[str]:
    if not sources:
        return list(SOURCES)
    resolved = []
    for key in sources:
        if key not in SOURCES:
            raise KeyError(f"unknown events source: {key!r}")
        resolved.append(key)
    return resolved


def _dedupe(events: list[Event]) -> list[Event]:
    """Drop repeats across sources, keyed on normalised title (first one wins)."""
    seen: set[str] = set()
    out: list[Event] = []
    for event in events:
        key = " ".join(event.title.lower().split())
        if key in seen:
            continue
        seen.add(key)
        out.append(event)
    return out


def upcoming(
    *,
    sources: list[str] | None = None,
    parish: str | None = None,
    query: str | None = None,
    limit: int = 20,
    client: http.HttpClient | None = None,
    cache_path: str | None = CACHE_PATH,
) -> list[Event]:
    """Return agenda events, optionally filtered by parish and free text.

    Merges the live agenda.ad RSS with the headless-browser ``eventlab`` cache
    (many more sources), de-duplicated by title. The cache is best-effort: if it is
    missing or stale, the RSS still answers on its own.
    """
    client = client or http.default_client
    collected: list[Event] = []
    for key in _resolve_sources(sources):
        source = SOURCES[key]
        try:
            data = client.get(source.url)
        except http.HttpError:
            continue
        try:
            collected.extend(parse_feed(data, source))
        except ET.ParseError:
            continue

    collected.extend(load_cache(cache_path))
    collected = _dedupe(collected)

    if parish:
        where = parish.lower()
        collected = [
            e
            for e in collected
            if (e.parish and where in e.parish.lower())
            or (e.location and where in e.location.lower())
        ]
    if query:
        needle = query.lower()
        collected = [
            e
            for e in collected
            if needle in e.title.lower() or needle in e.summary.lower()
        ]
    return collected[: max(0, limit)]
