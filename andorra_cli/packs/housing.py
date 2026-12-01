"""Housing pack — normalized real-estate listings and alert-ready filtering.

No Andorran estate agency publishes an API, and each site differs, so listings
are gathered by per-agency adapters (``bytes -> list[Listing]``) added
incrementally. What is stable and tested here is the normalized :class:`Listing`
model and :func:`filter_listings`, which — combined with
:mod:`andorra_cli.core.watch` — powers standing rental/sale alerts.
"""
from __future__ import annotations

import html as _html
import re
from dataclasses import dataclass, field
from urllib import robotparser
from urllib.parse import urlsplit

from ..core import config, http
from ..core.models import Source

#: Agency adapters register here as they are built and verified.
AGENCIES: dict[str, Source] = {}

#: BuscoCasa.ad — a server-rendered multi-agency portal for Andorra (live).
BUSCOCASA = Source(
    key="buscocasa",
    name="BuscoCasa",
    url="https://www.buscocasa.ad/ca/darrersanuncis",
    lang="ca",
)
AGENCIES[BUSCOCASA.key] = BUSCOCASA

#: Nou Aire — an Andorran agency whose latest listings are server-rendered on the
#: home page (one card per property), so they can be read on demand (live).
NOUAIRE = Source(
    key="nouaire",
    name="Nou Aire",
    url="https://www.nouaire.com/",
    lang="ca",
)
AGENCIES[NOUAIRE.key] = NOUAIRE

#: The seven parishes, matched inside a listing's title to locate it.
PARISHES: tuple[str, ...] = (
    "Andorra la Vella",
    "Escaldes",
    "Encamp",
    "Canillo",
    "Ordino",
    "La Massana",
    "Sant Julià",
)


@dataclass(frozen=True, slots=True)
class Listing:
    title: str
    url: str
    agency: str
    operation: str  # "rent" or "sale"
    price_eur: float | None = None
    rooms: int | None = None
    area_m2: float | None = None
    parish: str | None = None
    raw: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "url": self.url,
            "agency": self.agency,
            "operation": self.operation,
            "price_eur": self.price_eur,
            "rooms": self.rooms,
            "area_m2": self.area_m2,
            "parish": self.parish,
        }


def filter_listings(
    listings: list[Listing],
    *,
    operation: str | None = None,
    max_price: float | None = None,
    min_rooms: int | None = None,
    parish: str | None = None,
    query: str | None = None,
) -> list[Listing]:
    """Filter listings by operation, price ceiling, rooms, parish and free text."""
    results = list(listings)
    if operation:
        results = [x for x in results if x.operation == operation]
    if max_price is not None:
        results = [x for x in results if x.price_eur is not None and x.price_eur <= max_price]
    if min_rooms is not None:
        results = [x for x in results if x.rooms is not None and x.rooms >= min_rooms]
    if parish:
        where = parish.lower()
        results = [x for x in results if x.parish and where in x.parish.lower()]
    if query:
        needle = query.lower()
        results = [x for x in results if needle in x.title.lower()]
    results.sort(key=lambda x: (x.price_eur if x.price_eur is not None else float("inf")))
    return results


# --- BuscoCasa adapter (bytes -> list[Listing]) -----------------------------

_CARD_RE = re.compile(
    r'<a href="(https://www\.buscocasa\.ad/ca/immoble/\d+[^"]*)"(.*?)</a>', re.S
)
_H2_RE = re.compile(r"<h2>(.*?)</h2>", re.S)
_EM_RE = re.compile(r"<em>(.*?)</em>", re.S)
_PRICE_RE = re.compile(r"(\d[\d.]*)\s*(?:&euro;|€)")
_IMG_ALT_RE = re.compile(r'<img[^>]+alt="([^"]*)"')
_M2_RE = re.compile(r"(\d+)\s*m2", re.I)
_HAB_RE = re.compile(r"(\d+)\s*hab", re.I)
_TAG_RE = re.compile(r"<[^>]+>")


def _text(fragment: str) -> str:
    return " ".join(_html.unescape(_TAG_RE.sub(" ", fragment or "")).split())


def _price(fragment: str) -> float | None:
    match = _PRICE_RE.search(fragment)
    if not match:
        return None
    return float(match.group(1).replace(".", ""))


def _operation(text: str) -> str:
    # Portals write the operation in Catalan or Spanish; match both. Anything not
    # recognized as a rental (lloguer/alquiler/rent) is treated as a sale.
    lowered = text.lower()
    if any(k in lowered for k in ("llog", "alquil", "rent")):
        return "rent"
    return "sale"


def _parish(text: str) -> str | None:
    lowered = text.lower()
    for parish in PARISHES:
        if parish.lower() in lowered:
            return parish
    return None


def parse_buscocasa(payload: bytes) -> list[Listing]:
    """Parse a BuscoCasa listing page into :class:`Listing` objects (pure).

    Cards without a title are skipped; price/area/rooms/parish are best-effort
    and left ``None`` when the card does not state them (never invented).
    """
    text = payload.decode("utf-8", errors="replace")
    listings: list[Listing] = []
    for match in _CARD_RE.finditer(text):
        url, body = match.group(1), match.group(2)
        h2 = _H2_RE.search(body)
        title = _text(h2.group(1)) if h2 else ""
        if not title:
            continue
        em = _EM_RE.search(body)
        details = _text(em.group(1)) if em else ""
        m2 = _M2_RE.search(details)
        hab = _HAB_RE.search(details)
        alt = _IMG_ALT_RE.search(body)
        agency = _text(alt.group(1)) if alt and _text(alt.group(1)) else BUSCOCASA.name
        listings.append(
            Listing(
                title=title,
                url=url,
                agency=agency,
                operation=_operation(f"{details} {url}"),
                price_eur=_price(body),
                rooms=int(hab.group(1)) if hab else None,
                area_m2=float(m2.group(1)) if m2 else None,
                parish=_parish(title),
            )
        )
    return listings


def buscocasa(*, client: http.HttpClient | None = None) -> list[Listing]:
    """Fetch BuscoCasa's latest-listings page live and parse it into Listings."""
    client = client or http.default_client
    return parse_buscocasa(client.get(BUSCOCASA.url))


# --- Nou Aire adapter (bytes -> list[Listing]) ------------------------------
# Each property is a ``<div class="card">`` whose anchor URL already encodes the
# operation, type, parish, rooms, baths and area, e.g.
#   /ca/ref31467_comprar-apartamento-escaldes-engordany-3habitaciones-2banos-105metros.html
# The visible card then carries the type, location, description and price.

_NOU_HREF_RE = re.compile(r'href="(/ca/ref\d+_[^"]+\.html)"')
_NOU_H4_RE = re.compile(r"<h4[^>]*>(.*?)</h4>", re.S)
_NOU_LOC_RE = re.compile(r'<p class="card-location">(.*?)</p>', re.S)
_NOU_PRICE_RE = re.compile(r'class="price">\s*([\d.]+)')
_NOU_ROOMS_RE = re.compile(r"(\d+)habitacion", re.I)
_NOU_AREA_RE = re.compile(r"(\d+)metros", re.I)


def parse_nouaire(payload: bytes) -> list[Listing]:
    """Parse Nou Aire's home cards into :class:`Listing` objects (pure).

    Cards without a property URL are skipped; price/area/rooms/parish are
    best-effort and left ``None`` when absent (never invented).
    """
    text = payload.decode("utf-8", errors="replace")
    listings: list[Listing] = []
    for segment in text.split('<div class="card">')[1:]:
        href = _NOU_HREF_RE.search(segment)
        if not href:
            continue
        url = "https://www.nouaire.com" + href.group(1)
        slug = href.group(1)
        h4 = _NOU_H4_RE.search(segment)
        kind = _text(h4.group(1)) if h4 else ""
        loc = _NOU_LOC_RE.search(segment)
        location = _text(loc.group(1)) if loc else ""
        title = " · ".join(p for p in (kind, location) if p) or _text(slug)
        price = _NOU_PRICE_RE.search(segment)
        rooms = _NOU_ROOMS_RE.search(slug)
        area = _NOU_AREA_RE.search(slug)
        listings.append(
            Listing(
                title=title,
                url=url,
                agency=NOUAIRE.name,
                operation=_operation(slug),
                price_eur=float(price.group(1).replace(".", "")) if price else None,
                rooms=int(rooms.group(1)) if rooms else None,
                area_m2=float(area.group(1)) if area else None,
                parish=_parish(location),
            )
        )
    return listings


def nouaire(*, client: http.HttpClient | None = None) -> list[Listing]:
    """Fetch Nou Aire's home page live and parse its cards into Listings."""
    client = client or http.default_client
    return parse_nouaire(client.get(NOUAIRE.url))


# --- Legality gate + multi-portal aggregation -------------------------------
#: Registered portals, each a (Source, parser) pair. Add more as adapters are
#: built and verified. Portals whose terms forbid automated access (e.g. the big
#: Spanish aggregators) are deliberately NOT here; only Andorran sources whose
#: robots.txt permits on-demand reading are included — and that permission is
#: re-checked live by :func:`robots_allows` before every fetch.
PORTALS: tuple[tuple[Source, "object"], ...] = (
    (BUSCOCASA, parse_buscocasa),
    (NOUAIRE, parse_nouaire),
)


def robots_allows(url: str, *, client: http.HttpClient | None = None) -> bool:
    """Return True if the site's ``robots.txt`` permits *our* User-Agent to fetch
    *url*. If robots.txt cannot be retrieved, access is allowed by convention
    (no robots file = no restriction); any explicit ``Disallow`` is honored.
    """
    client = client or http.default_client
    parts = urlsplit(url)
    robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
    try:
        body = client.get(robots_url, ttl=3600).decode("utf-8", errors="replace")
    except Exception:
        return True
    parser = robotparser.RobotFileParser()
    parser.parse(body.splitlines())
    return bool(parser.can_fetch(config.USER_AGENT, url))


def all_listings(
    *, client: http.HttpClient | None = None
) -> tuple[list[Listing], list[str], list[str]]:
    """Aggregate live listings across every registered portal.

    Each portal is fetched only if its ``robots.txt`` allows it (superlegal), and
    a portal that is disallowed or momentarily fails is skipped without sinking
    the rest. Returns ``(listings, covered, skipped)`` where *covered*/*skipped*
    are the portal names, so the caller can report coverage honestly.
    """
    client = client or http.default_client
    listings: list[Listing] = []
    covered: list[str] = []
    skipped: list[str] = []
    for source, parser in PORTALS:
        try:
            if not robots_allows(source.url, client=client):
                skipped.append(source.name)
                continue
            listings.extend(parser(client.get(source.url)))
            covered.append(source.name)
        except Exception:
            skipped.append(source.name)
    return listings, covered, skipped
