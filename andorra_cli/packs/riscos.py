"""Riscos pack — reverse-geocode a point to its natural-hazard profile.

Source: the Govern's open "Perillositat geològica" map service on ``sig.govern.ad``
(IDE): the official geological-hazard zoning, split by hazard type — rockfall
(*caiguda de blocs*), debris flows (*corrents d'arrossegalls*), shallow slides
(*esllavissades*) and large movements (*grans moviments*) — each polygon carrying a
hazard level (``molt baixa`` … ``molt alta``). This pack reverse-geocodes a point to
the hazards that affect it and how severe each is, via the service's ``identify``
operation (one request across every hazard layer). Official data, never invented.
"""
from __future__ import annotations

import json
import unicodedata
from urllib.parse import quote

from ..core import http

MAPSERVER = "https://sig.govern.ad/server/rest/services/IDE/Perillositat_geologica/MapServer"

#: Hazard level -> severity rank (for ordering worst-first).
_ORDRE = {
    "molt alta": 5,
    "alta": 4,
    "mitjana": 3,
    "moderada": 3,
    "mitja": 3,
    "baixa": 2,
    "molt baixa": 1,
}

#: Layers that are not a per-type hazard polygon (skipped).
_SKIP = frozenset({"zona d'estudi", "perillositat maxima"})


def _fold(text: str) -> str:
    norm = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in norm if unicodedata.category(c) != "Mn")


def _clean(value) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


def _ordre(nivell: str | None) -> int:
    return _ORDRE.get(_fold(nivell or ""), 0)


def identify_url(lat: float, lon: float, *, tolerance: int = 3) -> str:
    """Identify URL for every hazard layer at a point."""
    geom = quote(json.dumps({"x": lon, "y": lat, "spatialReference": {"wkid": 4326}}))
    d = 0.01
    extent = f"{lon - d},{lat - d},{lon + d},{lat + d}"
    return (
        f"{MAPSERVER}/identify?geometry={geom}&geometryType=esriGeometryPoint&sr=4326"
        f"&layers=all&tolerance={int(tolerance)}&mapExtent={extent}"
        f"&imageDisplay=800,800,96&returnGeometry=false&f=json"
    )


def parse_riscos(payload: dict) -> list[dict]:
    """Per-type hazards at the point ``{tipus, nivell}`` (pure function).

    The study-area and combined-maximum layers are skipped; duplicates collapse;
    sorted worst-first.
    """
    best: dict[str, str] = {}  # hazard type -> its highest level at the point
    for result in payload.get("results", []) or []:
        tipus = _clean(result.get("layerName"))
        nivell = _clean((result.get("attributes") or {}).get("PERILL"))
        if not tipus or not nivell or _fold(tipus) in _SKIP:
            continue
        if tipus not in best or _ordre(nivell) > _ordre(best[tipus]):
            best[tipus] = nivell
    rows = [{"tipus": tipus, "nivell": nivell} for tipus, nivell in best.items()]
    rows.sort(key=lambda r: (-_ordre(r["nivell"]), r["tipus"].lower()))
    return rows


def riscos(lat: float, lon: float, *, client: http.HttpClient | None = None) -> dict:
    """Reverse-geocode a point to its geological-hazard profile (Perillositat geològica).

    Returns the hazards affecting the point (rockfall, debris flows, slides, large
    movements) and the level of each, worst first, plus the overall maximum level.
    Official hazard zoning; a point outside the studied areas returns none.
    """
    client = client or http.default_client
    rows = parse_riscos(client.get_json(identify_url(lat, lon)))
    return {
        "count": len(rows),
        "lat": lat,
        "lon": lon,
        "riscos": rows,
        "nivell_maxim": rows[0]["nivell"] if rows else None,
        "font": "Govern d'Andorra · dades obertes (Perillositat geològica, IDE)",
        "nota": (
            "Perillositat geològica oficial al punt, per tipus (caiguda de blocs, "
            "corrents d'arrossegalls, esllavissades, grans moviments) i nivell (molt "
            "baixa … molt alta). Zonificació oficial, mai inventada."
            if rows
            else "No hi ha dades de perillositat geològica en aquest punt (fora de les "
            "zones d'estudi). No s'inventa cap nivell."
        ),
    }
