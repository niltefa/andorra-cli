"""Adreces pack — an address geocoder for Andorra (official INSPIRE address layer).

Source: the Govern's open "Adreces" map service on ``sig.govern.ad`` (layer 1, no
key): ~11 600 geolocated postal addresses following the INSPIRE schema. The layer's
text search is accent-sensitive, so a plain ``LIKE`` on accent-free user input
misses streets like *camí*. This pack sidesteps that: it fetches the ~727 distinct
street names once, matches the query against them **accent-insensitively** in
Python, then asks the layer for those exact streets' addresses (optionally a house
number / parish) and returns their coordinates. Official data, never invented.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from urllib.parse import quote

from ..core import http

LAYER = "https://sig.govern.ad/server/rest/services/IDE/Adreces/MapServer/1"

_STREET = "THOROUGHFARENAME"
_NUMBER = "LD_ADDRESSNUMBER"
_NUMGEN = "LD_ADDRESSIDENTIFIERGENERAL"
_PARISH = "ADMINUNITNAME_2NDORDER"
_POBLE = "Poble"
_CP = "POSTALDESCRIPTOR"
_OUT_FIELDS = f"{_STREET},{_NUMBER},{_NUMGEN},{_PARISH},{_POBLE},{_CP}"

_TRAILING_NUM_RE = re.compile(r"^(.*?)[\s,]+(\d+[a-zA-Z]?)\s*$")


def _fold(text: str) -> str:
    """Lowercase + strip accents, for forgiving substring matching."""
    norm = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in norm if unicodedata.category(c) != "Mn")


def _clean(value) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


def streets_url() -> str:
    """Query URL for the distinct street names (one light, cacheable request)."""
    return (
        f"{LAYER}/query?where={quote(f'{_STREET} IS NOT NULL')}"
        f"&outFields={_STREET}&returnDistinctValues=true&returnGeometry=false&f=json"
    )


def parse_streets(payload: dict) -> list[str]:
    """The distinct street names from a distinct-values payload (pure)."""
    names = []
    for feature in payload.get("features", []) or []:
        name = _clean((feature.get("attributes") or {}).get(_STREET))
        if name:
            names.append(name)
    return names


def match_streets(names: list[str], query: str, *, limit: int = 8) -> list[str]:
    """Street names where every (accent-folded) query token is a substring."""
    tokens = [t for t in _fold(query).split() if t]
    if not tokens:
        return []
    matches = [n for n in names if all(t in _fold(n) for t in tokens)]
    # shortest names first — a closer match to a short query
    matches.sort(key=lambda n: (len(n), n.lower()))
    return matches[: max(1, limit)]


def _split_number(query: str, numero: str | None) -> tuple[str, str | None]:
    """Pull a trailing house number out of the query when one wasn't given."""
    if numero:
        return query, str(numero)
    match = _TRAILING_NUM_RE.match(query or "")
    if match:
        return match.group(1).strip(), match.group(2)
    return query, None


def _sql_list(values: list[str]) -> str:
    """A SQL ``IN`` list, with single quotes escaped."""
    return ", ".join("'" + v.replace("'", "''") + "'" for v in values)


def addresses_url(streets: list[str], *, parroquia: str | None = None) -> str:
    """Query URL for the addresses of the given exact streets (WGS84 geometry)."""
    where = f"{_STREET} IN ({_sql_list(streets)})"
    if parroquia:
        where += f" AND UPPER({_PARISH}) LIKE '%{parroquia.upper().replace(chr(39), chr(39) * 2)}%'"
    return (
        f"{LAYER}/query?where={quote(where)}"
        f"&outFields={_OUT_FIELDS}&outSR=4326&returnGeometry=true"
        f"&resultRecordCount=1000&f=json"
    )


def parse_addresses(payload: dict) -> list[dict]:
    """Turn an address payload into geocoded dicts (pure function).

    Each item is ``{via, numero, poble, parroquia, codi_postal, lat, lon}``.
    Addresses without coordinates are dropped.
    """
    rows: list[dict] = []
    for feature in payload.get("features", []) or []:
        attrs = feature.get("attributes", {})
        geom = feature.get("geometry") or {}
        lat, lon = geom.get("y"), geom.get("x")
        if lat is None or lon is None:
            continue
        rows.append(
            {
                "via": _clean(attrs.get(_STREET)),
                "numero": _clean(attrs.get(_NUMBER)) or _clean(attrs.get(_NUMGEN)),
                "poble": _clean(attrs.get(_POBLE)),
                "parroquia": _clean(attrs.get(_PARISH)),
                "codi_postal": _clean(attrs.get(_CP)),
                "lat": lat,
                "lon": lon,
            }
        )
    return rows


def _num_key(value: str | None):
    """Sort key for a house number: numeric part first, then the raw string."""
    if not value:
        return (1, 0, "")
    match = re.match(r"(\d+)", value)
    return (0, int(match.group(1)) if match else 0, value.lower())


def geocodifica(
    query: str,
    *,
    numero: str | None = None,
    parroquia: str | None = None,
    limit: int = 20,
    client: http.HttpClient | None = None,
) -> dict:
    """Geocode an Andorran address: street (+ optional number / parish) -> coordinates.

    Matches the street accent-insensitively against the official address register, so
    ``"cami de les marrades 5"`` finds *camí de les Marrades, 5*. A trailing number in
    *query* is used as the house number when *numero* isn't given.
    """
    client = client or http.default_client
    street_query, numero = _split_number(query or "", numero)
    streets = match_streets(parse_streets(client.get_json(streets_url())), street_query)
    if not streets:
        return {
            "count": 0,
            "query": query,
            "resultats": [],
            "vies_coincidents": [],
            "font": "Govern d'Andorra · dades obertes (Adreces, INSPIRE)",
            "nota": "Cap via coincideix amb la cerca. Prova amb menys paraules o comprova el nom.",
        }
    rows = parse_addresses(client.get_json(addresses_url(streets, parroquia=parroquia)))
    if numero:
        want = _fold(numero)
        exact = [r for r in rows if r["numero"] and _fold(r["numero"]) == want]
        rows = exact or rows
    rows.sort(key=lambda r: ((r["via"] or "").lower(), _num_key(r["numero"])))
    shown = rows[: max(0, limit)]
    return {
        "count": len(shown),
        "query": query,
        "resultats": shown,
        "vies_coincidents": streets,
        "font": "Govern d'Andorra · dades obertes (Adreces, INSPIRE)",
        "nota": (
            "Geocodificació sobre el registre oficial d'adreces d'Andorra. Les "
            "coordenades són del punt oficial de l'adreça; mai inventades."
        ),
    }


# ------------------------------------------------ reverse geocoding (point -> address) ---
def _dist_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Metres between two WGS84 points (equirectangular; fine at address scale)."""
    mean = math.radians((lat1 + lat2) / 2)
    x = math.radians(lon2 - lon1) * math.cos(mean)
    y = math.radians(lat2 - lat1)
    return 6371000 * math.hypot(x, y)


def reverse_url(lat: float, lon: float, *, radi_m: int) -> str:
    """Spatial query URL for the addresses within *radi_m* metres of a point."""
    geom = quote(json.dumps({"x": lon, "y": lat, "spatialReference": {"wkid": 4326}}))
    return (
        f"{LAYER}/query?geometry={geom}&geometryType=esriGeometryPoint&inSR=4326"
        f"&distance={int(radi_m)}&units=esriSRUnit_Meter"
        f"&spatialRel=esriSpatialRelIntersects&outFields={_OUT_FIELDS}"
        f"&outSR=4326&returnGeometry=true&resultRecordCount=400&f=json"
    )


def inversa(
    lat: float,
    lon: float,
    *,
    radi_m: int = 250,
    limit: int = 5,
    client: http.HttpClient | None = None,
) -> dict:
    """Reverse-geocode a point: coordinates -> the nearest official addresses.

    Searches the address register within *radi_m* metres and returns them ordered by
    distance (closest first), each with ``distancia_m``. Official addresses, never invented.
    """
    client = client or http.default_client
    rows = parse_addresses(client.get_json(reverse_url(lat, lon, radi_m=radi_m)))
    for row in rows:
        row["distancia_m"] = round(_dist_m(lat, lon, row["lat"], row["lon"]))
    rows.sort(key=lambda r: r["distancia_m"])
    shown = rows[: max(0, limit)]
    return {
        "count": len(shown),
        "lat": lat,
        "lon": lon,
        "radi_m": radi_m,
        "resultats": shown,
        "font": "Govern d'Andorra · dades obertes (Adreces, INSPIRE)",
        "nota": (
            "Adreces oficials més properes al punt, ordenades per distància. Si no "
            "n'hi ha cap, amplia el radi; a muntanya pot no haver-hi adreces a prop."
            if shown
            else "Cap adreça dins del radi; prova a ampliar radi_m o revisa les coordenades."
        ),
    }
