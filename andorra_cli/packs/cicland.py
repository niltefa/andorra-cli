"""Cicland pack — Andorra's public secure bike-parking stations (Cicland).

Source: the government mobility API (``app.mobilitat.ad/api/v1/points/ca``,
category 8), which is open and needs no key. Each station has a place name and,
in its text, how many anchoring points (``punts``) it offers. This pack returns
those official stations as-is; the point count is parsed from the official field,
never invented.
"""
from __future__ import annotations

import re

from ..core import http
from . import roads

#: The mobility-API category id for Cicland bike stations.
CATEGORY = 8

_COUNT_RE = re.compile(r"(\d+)")


def _punts(text: str) -> int | None:
    """Number of anchoring points from a station's text (``6 punts``)."""
    match = _COUNT_RE.search(text or "")
    return int(match.group(1)) if match else None


def parse_estacions(points: list[roads.Point]) -> list[dict]:
    """Turn Cicland :class:`roads.Point` objects into plain dicts (pure function).

    Each item is ``{lloc, punts, lat, lon}``, sorted by capacity (most first).
    """
    rows = [
        {"lloc": p.title, "punts": _punts(p.text), "lat": p.lat, "lon": p.lon}
        for p in points
    ]
    rows.sort(key=lambda r: (-(r["punts"] or 0), r["lloc"].lower()))
    return rows


def estacions(
    *,
    query: str | None = None,
    limit: int = 40,
    client: http.HttpClient | None = None,
) -> dict:
    """Public Cicland bike-parking stations in Andorra (official mobility data).

    Optional *query* filters by place name. Returns each station's location and how
    many anchoring points it has.
    """
    rows = parse_estacions(roads.points(category=CATEGORY, client=client))
    if query:
        needle = query.lower()
        rows = [r for r in rows if needle in r["lloc"].lower()]
    shown = rows[: max(0, limit)]
    return {
        "count": len(shown),
        "estacions": shown,
        "total_punts": sum(r["punts"] or 0 for r in shown),
        "font": "Govern d'Andorra · mobilitat (estacions Cicland)",
        "nota": (
            "Ubicacions oficials de les estacions d'aparcament segur de bicicletes "
            "(Cicland), amb els punts d'ancoratge de cada una. L'ocupació en temps real "
            "no es publica en aquesta font."
        ),
    }
