"""Patrimoni pack — Andorra's official cultural-heritage registry (béns immobles).

Source: the Govern's open "Patrimoni cultural" map service on ``sig.govern.ad``
(layer 12, no key). The ~126 protected immovable assets (BIC/BI) — churches,
bridges, manor houses, schools… — each with its classification, type,
architectural style, period, parish and address. Geometry is a polygon, so this
pack returns its centroid (in WGS84) as the map point. Official data, never
invented.
"""
from __future__ import annotations

import unicodedata
from urllib.parse import quote

from ..core import http

LAYER = (
    "https://sig.govern.ad/server/rest/services/IDE/"
    "Patrimoni_cultural/MapServer/12"
)

_OUT_FIELDS = "Codi,Nom,Classific,Parroquia,Datacio,Adreca,Tipus_be,Estil"


def _fold(text: str) -> str:
    """Lowercase + strip accents, for forgiving substring matching."""
    norm = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in norm if unicodedata.category(c) != "Mn")


def _clean(value) -> str | None:
    """Trim a string field; blank/whitespace becomes ``None``."""
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned or None


def _centroid(geom: dict) -> tuple[float | None, float | None]:
    """Average vertex of a polygon's outer ring, as ``(lat, lon)``."""
    rings = (geom or {}).get("rings") or []
    if not rings or not rings[0]:
        return (None, None)
    points = rings[0]
    lon = sum(p[0] for p in points) / len(points)
    lat = sum(p[1] for p in points) / len(points)
    return (round(lat, 6), round(lon, 6))


def build_query(*, where: str = "1=1", limit: int = 200) -> str:
    """ArcGIS query URL for the heritage layer, asking for WGS84 geometry."""
    return (
        f"{LAYER}/query?where={quote(where)}"
        f"&outFields={_OUT_FIELDS}&outSR=4326&returnGeometry=true"
        f"&resultRecordCount={int(limit)}&f=json"
    )


def parse_bens(payload: dict) -> list[dict]:
    """Turn the feature payload into heritage-asset dicts (pure function).

    Each item is ``{codi, nom, tipus, classificacio, parroquia, estil, datacio,
    adreca, lat, lon}``. Assets without a name are dropped; sorted by parish then
    name.
    """
    rows: list[dict] = []
    for feature in payload.get("features", []) or []:
        attrs = feature.get("attributes", {})
        name = _clean(attrs.get("Nom"))
        if not name:
            continue
        lat, lon = _centroid(feature.get("geometry"))
        rows.append(
            {
                "codi": _clean(attrs.get("Codi")),
                "nom": name,
                "tipus": _clean(attrs.get("Tipus_be")),
                "classificacio": _clean(attrs.get("Classific")),
                "parroquia": _clean(attrs.get("Parroquia")),
                "estil": _clean(attrs.get("Estil")),
                "datacio": _clean(attrs.get("Datacio")),
                "adreca": _clean(attrs.get("Adreca")),
                "lat": lat,
                "lon": lon,
            }
        )
    rows.sort(key=lambda r: ((r["parroquia"] or "").lower(), r["nom"].lower()))
    return rows


def bens(
    *,
    tipus: str | None = None,
    parroquia: str | None = None,
    classificacio: str | None = None,
    query: str | None = None,
    limit: int = 40,
    client: http.HttpClient | None = None,
) -> dict:
    """Official protected cultural-heritage assets in Andorra (Govern open data).

    Filter by *tipus* (``"església"``, ``"pont"``, ``"casa pairal"``…),
    *parroquia*, *classificacio* (``"monument"``, ``"zona arqueològica"``…) and/or
    a free-text *query* over the name — all accent-insensitive. ``tipus_disponibles``
    lists the asset types present.
    """
    client = client or http.default_client
    rows = parse_bens(client.get_json(build_query(limit=300)))
    if tipus:
        needle = _fold(tipus)
        rows = [r for r in rows if r["tipus"] and needle in _fold(r["tipus"])]
    if parroquia:
        needle = _fold(parroquia)
        rows = [r for r in rows if r["parroquia"] and needle in _fold(r["parroquia"])]
    if classificacio:
        needle = _fold(classificacio)
        rows = [r for r in rows if r["classificacio"] and needle in _fold(r["classificacio"])]
    if query:
        needle = _fold(query)
        rows = [r for r in rows if needle in _fold(r["nom"])]
    shown = rows[: max(0, limit)]
    tipus_disponibles = sorted({r["tipus"] for r in rows if r["tipus"]})
    return {
        "count": len(shown),
        "total": len(rows),
        "bens": shown,
        "tipus_disponibles": tipus_disponibles,
        "font": "Govern d'Andorra · dades obertes (Patrimoni cultural, béns immobles BIC/BI)",
        "nota": (
            "Registre oficial del patrimoni cultural immoble protegit (monuments, "
            "esglésies, ponts, cases pairals…), amb classificació, estil, datació i "
            "parròquia. Dada oficial, mai inventada."
        ),
    }
