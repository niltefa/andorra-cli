"""Normalized domain models shared across packs.

Plain stdlib dataclasses: no pydantic needed for the core. Each model knows how
to render itself as a JSON-safe dict so MCP tools and the CLI share one shape.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass(frozen=True, slots=True)
class Source:
    """A data source (a news feed, an agenda, an operator...)."""

    key: str
    name: str
    url: str
    lang: str = "ca"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Article:
    """A normalized news item."""

    title: str
    url: str
    source: str
    source_name: str
    summary: str = ""
    category: str | None = None
    published: str | None = None  # ISO-8601 when parseable, else raw string
    published_ts: float | None = None  # epoch seconds for sorting, or None

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("published_ts", None)
        return d


@dataclass(frozen=True, slots=True)
class Event:
    """A cultural/tourism agenda entry."""

    title: str
    url: str
    source: str
    start: str | None = None
    end: str | None = None
    location: str | None = None
    parish: str | None = None
    summary: str = ""
    category: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Place:
    """A point of interest (restaurant, shop, service...)."""

    name: str
    kind: str  # e.g. "restaurant", "cafe", "pharmacy"
    lat: float | None = None
    lon: float | None = None
    parish: str | None = None
    address: str | None = None
    phone: str | None = None
    website: str | None = None
    cuisine: str | None = None
    tags: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)
