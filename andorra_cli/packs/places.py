"""Places pack — restaurants and points of interest via OpenStreetMap/Overpass.

Andorra has no official open place registry, so we use OpenStreetMap through the
Overpass API: open data, stable JSON, no key. Reservations and management are
side effects and live in the action layer, not here.
"""
from __future__ import annotations

import os
from urllib.parse import quote

from ..core import http
from ..core.models import Place

#: Overpass endpoints tried in order. The public EU mirrors (kumi, de) are often
#: overloaded or rate-limit anonymous clients, so a reliable mirror leads and they
#: remain as fallbacks. Every query is a fixed Andorra bbox — no user data.
#:
#: A dedicated Overpass instance (e.g. a local Andorra-only server) can be put first
#: by setting ``ANDORRA_OVERPASS_URL`` — it is tried before the public mirrors, which
#: stay as automatic fallback if it is unreachable. This makes the OSM tools fast and
#: reliable without depending on the flaky public infrastructure.
_PUBLIC_MIRRORS = (
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter",
)
_DEDICATED = (os.environ.get("ANDORRA_OVERPASS_URL") or "").strip()
OVERPASS_ENDPOINTS = ((_DEDICATED,) if _DEDICATED else ()) + _PUBLIC_MIRRORS
OVERPASS_URL = OVERPASS_ENDPOINTS[0]

#: Overpass is heavier and slower than the 8s default, so give it its own client.
_overpass_client = http.HttpClient(timeout=25.0, cache_ttl=600)

#: Andorra bounding box ``(south, west, north, east)``.
ANDORRA_BBOX = (42.42, 1.40, 42.66, 1.79)

#: OSM ``amenity`` values we expose as place kinds.
KINDS: frozenset[str] = frozenset(
    {
        "restaurant",
        "cafe",
        "bar",
        "fast_food",
        "pharmacy",
        "bank",
        "fuel",
        "hospital",
        "clinic",
        "doctors",
        "hotel",
        "parking",
        "school",
        "pub",
        "parking_entrance",
        "atm",
        "charging_station",
        "police",
        "townhall",
        "library",
        "fire_station",
        "taxi",
    }
)


#: Picnic/BBQ areas ("berenadors") are tagged across several OSM keys, not under a
#: single ``amenity``, and can be nodes *or* areas — hence a dedicated query.
PICNIC_SELECTORS: tuple[tuple[str, str], ...] = (
    ("tourism", "picnic_site"),
    ("amenity", "bbq"),
    ("leisure", "firepit"),
    ("leisure", "picnic_table"),
)
PICNIC_LABELS: dict[str, str] = {
    "picnic_site": "Berenador",
    "bbq": "Barbacoa",
    "firepit": "Foc a terra",
    "picnic_table": "Taula de pícnic",
}


def build_picnic_query(*, bbox=ANDORRA_BBOX, limit: int = 150) -> str:
    """Overpass query for every picnic/BBQ feature in Andorra (nodes and areas)."""
    south, west, north, east = bbox
    parts = "".join(
        f'nwr["{key}"="{val}"]({south},{west},{north},{east});'
        for key, val in PICNIC_SELECTORS
    )
    return f"[out:json][timeout:25];({parts});out tags center {int(limit)};"


def _picnic_kind(tags: dict) -> str:
    """The most specific picnic OSM value present in *tags*."""
    for key, val in PICNIC_SELECTORS:
        if tags.get(key) == val:
            return val
    return "picnic_site"


def parse_picnic(payload: dict) -> list[dict]:
    """Turn a picnic Overpass payload into plain dicts (named first). Pure."""
    out: list[dict] = []
    for element in payload.get("elements", []):
        tags = element.get("tags", {})
        center = element.get("center") or {}
        lat = element.get("lat", center.get("lat"))
        lon = element.get("lon", center.get("lon"))
        if lat is None or lon is None:
            continue
        kind = _picnic_kind(tags)
        label = PICNIC_LABELS.get(kind, "Zona de pícnic")
        out.append(
            {
                "nom": tags.get("name") or label,
                "tipus": label,
                "anonim": "name" not in tags,
                "parroquia": tags.get("addr:city"),
                "lat": lat,
                "lon": lon,
            }
        )
    out.sort(key=lambda r: (r["anonim"], r["nom"].lower()))
    return out


def picnic_sites(
    *,
    client: http.HttpClient | None = None,
    limit: int = 150,
    endpoints: tuple[str, ...] = OVERPASS_ENDPOINTS,
) -> list[dict]:
    """Andorra's picnic & BBQ areas ("berenadors") from OpenStreetMap."""
    client = client or _overpass_client
    suffix = "?data=" + quote(build_picnic_query(limit=limit))
    payload = None
    last_error: http.HttpError | None = None
    for base in endpoints:
        try:
            payload = client.get_json(base + suffix)
            break
        except http.HttpError as exc:
            last_error = exc
    if payload is None:
        raise last_error or http.HttpError("no Overpass endpoint available")
    return parse_picnic(payload)[: max(0, limit)]


def build_query(kind: str = "restaurant", *, bbox=ANDORRA_BBOX, limit: int = 50) -> str:
    """Build an Overpass QL query for *kind* within *bbox*."""
    south, west, north, east = bbox
    amenity = kind if kind in KINDS else "restaurant"
    return (
        "[out:json][timeout:25];"
        f'node["amenity"="{amenity}"]({south},{west},{north},{east});'
        f"out tags center {int(limit)};"
    )


def _address(tags: dict) -> str | None:
    street = tags.get("addr:street")
    if not street:
        return None
    number = tags.get("addr:housenumber")
    return f"{street} {number}".strip() if number else street


def parse_overpass(payload: dict, kind: str) -> list[Place]:
    """Turn an Overpass JSON payload into :class:`Place` objects (pure)."""
    places: list[Place] = []
    for element in payload.get("elements", []):
        tags = element.get("tags", {})
        name = tags.get("name")
        if not name:
            continue
        center = element.get("center") or {}
        places.append(
            Place(
                name=name,
                kind=kind,
                lat=element.get("lat", center.get("lat")),
                lon=element.get("lon", center.get("lon")),
                parish=tags.get("addr:city"),
                address=_address(tags),
                phone=tags.get("phone") or tags.get("contact:phone"),
                website=tags.get("website") or tags.get("contact:website"),
                cuisine=tags.get("cuisine"),
                tags=tags,
            )
        )
    return places


def search(
    *,
    kind: str = "restaurant",
    query: str | None = None,
    parish: str | None = None,
    limit: int = 25,
    client: http.HttpClient | None = None,
    endpoints: tuple[str, ...] = OVERPASS_ENDPOINTS,
) -> list[Place]:
    """Search Andorran places of a given *kind*, optionally filtered.

    Tries each Overpass endpoint in turn and uses the first that answers.
    """
    client = client or _overpass_client
    overpass = build_query(kind, limit=max(limit * 2, 50))
    suffix = "?data=" + quote(overpass)
    payload = None
    last_error: http.HttpError | None = None
    for base in endpoints:
        try:
            payload = client.get_json(base + suffix)
            break
        except http.HttpError as exc:
            last_error = exc
    if payload is None:
        raise last_error or http.HttpError("no Overpass endpoint available")
    places = parse_overpass(payload, kind)

    if query:
        needle = query.lower()
        places = [
            p
            for p in places
            if needle in p.name.lower()
            or (p.cuisine is not None and needle in p.cuisine.lower())
        ]
    if parish:
        where = parish.lower()
        places = [p for p in places if p.parish and where in p.parish.lower()]

    places.sort(key=lambda p: p.name.lower())
    return places[: max(0, limit)]
