"""Estanys pack — Andorra's mountain lakes.

Source: the Govern's open "Estanys Andorra" hosted feature layer on
``sig.govern.ad`` (no key). ~182 lakes and tarns, ~83 of them named (the iconic
alpine lakes — Creussans, Més Amunt, els Meners…), each with its altitude and
surface area. Geometry is a polygon, so this pack returns its centroid (in WGS84)
as the map point. Official data, never invented; complements the refuges and GR
trails in :mod:`andorra_cli.packs.muntanya`.
"""
from __future__ import annotations

import unicodedata
from urllib.parse import quote

from ..core import http

LAYER = (
    "https://sig.govern.ad/server/rest/services/Hosted/"
    "Estanys_Andorra_WFL1/FeatureServer/0"
)


def _fold(text: str) -> str:
    """Lowercase + strip accents, for forgiving substring matching."""
    norm = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in norm if unicodedata.category(c) != "Mn")


def _clean(value) -> str | None:
    """Trim a string field; blank/whitespace becomes ``None``."""
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


def _num(value) -> int | None:
    """A positive number field as int, or ``None`` when absent/zero/non-numeric."""
    if not isinstance(value, (int, float)) or value <= 0:
        return None
    return int(value)


def _centroid(geom: dict) -> tuple[float | None, float | None]:
    """Average vertex of a polygon's outer ring, as ``(lat, lon)``."""
    rings = (geom or {}).get("rings") or []
    if not rings or not rings[0]:
        return (None, None)
    points = rings[0]
    lon = sum(p[0] for p in points) / len(points)
    lat = sum(p[1] for p in points) / len(points)
    return (round(lat, 6), round(lon, 6))


def build_query(*, where: str = "1=1", limit: int = 400) -> str:
    """ArcGIS query URL for the lakes layer, asking for WGS84 geometry."""
    return (
        f"{LAYER}/query?where={quote(where)}"
        f"&outFields=estany,altitud,area&outSR=4326&returnGeometry=true"
        f"&resultRecordCount={int(limit)}&f=json"
    )


def parse_estanys(payload: dict) -> list[dict]:
    """Turn the feature payload into lake dicts (pure function).

    Each item is ``{nom, anonim, altitud_m, area_m2, lat, lon}``. Entries without
    a centroid are dropped; named lakes sort first, then by altitude (highest first).
    """
    rows: list[dict] = []
    for feature in payload.get("features", []) or []:
        attrs = feature.get("attributes", {})
        lat, lon = _centroid(feature.get("geometry"))
        if lat is None or lon is None:
            continue
        name = _clean(attrs.get("estany"))
        rows.append(
            {
                "nom": name,
                "anonim": name is None,
                "altitud_m": _num(attrs.get("altitud")),
                "area_m2": _num(attrs.get("area")),
                "lat": lat,
                "lon": lon,
            }
        )
    rows.sort(key=lambda r: (r["anonim"], -(r["altitud_m"] or 0), (r["nom"] or "").lower()))
    return rows


def estanys(
    *,
    query: str | None = None,
    nomes_amb_nom: bool = False,
    limit: int = 40,
    client: http.HttpClient | None = None,
) -> dict:
    """Andorra's mountain lakes (Govern open data).

    Optional *query* filters by name (accent-insensitive); set *nomes_amb_nom* to
    drop the unnamed tarns. Named lakes come first, highest altitude first. Each
    lake carries its altitude and surface area.
    """
    client = client or http.default_client
    rows = parse_estanys(client.get_json(build_query(limit=400)))
    if nomes_amb_nom:
        rows = [r for r in rows if not r["anonim"]]
    if query:
        needle = _fold(query)
        rows = [r for r in rows if r["nom"] and needle in _fold(r["nom"])]
    shown = rows[: max(0, limit)]
    return {
        "count": len(shown),
        "total": len(rows),
        "total_amb_nom": sum(1 for r in rows if not r["anonim"]),
        "estanys": shown,
        "font": "Govern d'Andorra · dades obertes (Estanys Andorra)",
        "nota": (
            "Estanys i basses de muntanya d'Andorra, amb altitud i superfície. Els "
            "amb nom primer (els alpins icònics); molts petits no tenen nom. Dada "
            "oficial, mai inventada."
        ),
    }
