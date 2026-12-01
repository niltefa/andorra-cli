"""EV charging pack — Andorra's public electric-vehicle charging points.

Source: the government mobility API (``app.mobilitat.ad/api/v1/points/ca``,
category 5), which is open and needs no key. Each point carries a street address
(with its AD postal code, which maps to a parish) and, in its text, how many
charging sockets it has. This pack returns those official locations as-is — the
socket count and parish are parsed from the official fields, never invented.
"""
from __future__ import annotations

import re

from ..core import http
from . import roads

#: The mobility-API category id for EV charging points.
CATEGORY = 5

#: AD postal code -> parish (the code sits inside the point's address title).
_PARROQUIA_CP = {
    "AD100": "Canillo",
    "AD200": "Encamp",
    "AD300": "Ordino",
    "AD400": "La Massana",
    "AD500": "Andorra la Vella",
    "AD600": "Sant Julià de Lòria",
    "AD700": "Escaldes-Engordany",
}

_CP_RE = re.compile(r"AD[1-7]00")
_COUNT_RE = re.compile(r"(\d+)")
_TAG_RE = re.compile(r"<[^>]+>")


def _sockets(text: str) -> int | None:
    """Number of charging sockets from a point's text (``Punts de càrrega: 3``)."""
    plain = _TAG_RE.sub(" ", text)
    match = _COUNT_RE.search(plain)
    return int(match.group(1)) if match else None


def _parroquia(title: str) -> str | None:
    """Parish from the AD postal code embedded in the address, or ``None``."""
    match = _CP_RE.search(title)
    return _PARROQUIA_CP.get(match.group(0)) if match else None


def parse_punts(points: list[roads.Point]) -> list[dict]:
    """Turn EV-charging :class:`roads.Point` objects into plain dicts (pure).

    Each item is ``{adreca, endolls, parroquia, lat, lon}``. Sorted by socket
    count (most first), then address.
    """
    rows: list[dict] = []
    for p in points:
        rows.append(
            {
                "adreca": p.title,
                "endolls": _sockets(p.text),
                "parroquia": _parroquia(p.title),
                "lat": p.lat,
                "lon": p.lon,
            }
        )
    rows.sort(key=lambda r: (-(r["endolls"] or 0), r["adreca"].lower()))
    return rows


def punts_carrega(
    *,
    parroquia: str | None = None,
    query: str | None = None,
    limit: int = 40,
    client: http.HttpClient | None = None,
) -> dict:
    """Public EV charging points in Andorra (official government mobility data).

    Filter by *parroquia* (derived from the AD postal code) and/or a free-text
    *query* over the address. Returns the locations and how many sockets each has.
    """
    rows = parse_punts(roads.points(category=CATEGORY, client=client))
    if query:
        needle = query.lower()
        rows = [r for r in rows if needle in r["adreca"].lower()]
    if parroquia:
        where = parroquia.lower()
        rows = [r for r in rows if r["parroquia"] and where in r["parroquia"].lower()]
    shown = rows[: max(0, limit)]
    return {
        "count": len(shown),
        "punts": shown,
        "total_endolls": sum(r["endolls"] or 0 for r in shown),
        "font": "Govern d'Andorra · mobilitat (punts de càrrega oficials)",
        "nota": (
            "Ubicacions oficials dels punts de càrrega públics. El nombre d'endolls "
            "surt del camp oficial; la disponibilitat en temps real de cada endoll no "
            "es publica en aquesta font."
        ),
    }
