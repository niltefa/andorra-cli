"""Turisme pack — Andorra's official tourist points of interest.

Source: the Govern's open "POIS turisme Andorra" dataset, a hosted ArcGIS feature
layer on ``sig.govern.ad`` (no key). ~395 points of interest — churches, mountain
refuges, sports spots, campsites, parks and general sights — each with its name,
category, parish, altitude and coordinates (requested back in WGS84). This pack
returns them as-is: the official tourism data, never invented.
"""
from __future__ import annotations

import unicodedata
from urllib.parse import quote

from ..core import http

LAYER = (
    "https://sig.govern.ad/server/rest/services/Hosted/"
    "Mapa_POIS_turisme_Andorra_WFL1/FeatureServer/0"
)

#: Parish id (canonical order) -> name, as used by the dataset's ``parroquia_``.
_PARROQUIES = {
    1: "Canillo",
    2: "Encamp",
    3: "Ordino",
    4: "La Massana",
    5: "Andorra la Vella",
    6: "Sant Julià de Lòria",
    7: "Escaldes-Engordany",
}

_OUT_FIELDS = "nom,nom_ca,categoria,adr_geocod,altitud,web,parroquia_,cat_poi"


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


def build_query(*, where: str = "1=1", limit: int = 400) -> str:
    """ArcGIS query URL for the POI layer, asking for WGS84 geometry."""
    return (
        f"{LAYER}/query?where={quote(where)}"
        f"&outFields={_OUT_FIELDS}&outSR=4326&returnGeometry=true"
        f"&resultRecordCount={int(limit)}&f=json"
    )


def parse_pois(payload: dict) -> list[dict]:
    """Turn the feature payload into plain POI dicts (pure function).

    Each item is ``{nom, tipus, categoria, parroquia, adreca, altitud_m, web, lat,
    lon}``. Points without a name or coordinates are dropped; sorted by category
    then name.
    """
    rows: list[dict] = []
    for feature in payload.get("features", []) or []:
        attrs = feature.get("attributes", {})
        geom = feature.get("geometry") or {}
        name = _clean(attrs.get("nom"))
        lat, lon = geom.get("y"), geom.get("x")
        if not name or lat is None or lon is None:
            continue
        altitude = attrs.get("altitud")
        rows.append(
            {
                "nom": name,
                "tipus": _clean(attrs.get("nom_ca")),
                "categoria": _clean(attrs.get("categoria")),
                "parroquia": _PARROQUIES.get(attrs.get("parroquia_")),
                "adreca": _clean(attrs.get("adr_geocod")),
                "altitud_m": altitude if isinstance(altitude, (int, float)) and altitude > 0 else None,
                "web": _clean(attrs.get("web")),
                "lat": lat,
                "lon": lon,
            }
        )
    rows.sort(key=lambda r: ((r["categoria"] or "").lower(), r["nom"].lower()))
    return rows


def pois(
    *,
    categoria: str | None = None,
    parroquia: str | None = None,
    query: str | None = None,
    limit: int = 40,
    client: http.HttpClient | None = None,
) -> dict:
    """Official tourist points of interest in Andorra (Govern open data).

    Filter by *categoria* (e.g. ``"esglesia"``, ``"refugi"``, ``"camping"``),
    *parroquia*, and/or a free-text *query* over the name — all accent-insensitive.
    The full list of categories present is returned in ``categories``.
    """
    client = client or http.default_client
    rows = parse_pois(client.get_json(build_query(limit=400)))
    if categoria:
        needle = _fold(categoria)
        rows = [r for r in rows if r["categoria"] and needle in _fold(r["categoria"])]
    if parroquia:
        needle = _fold(parroquia)
        rows = [r for r in rows if r["parroquia"] and needle in _fold(r["parroquia"])]
    if query:
        needle = _fold(query)
        rows = [r for r in rows if needle in _fold(r["nom"])]
    shown = rows[: max(0, limit)]
    categories = sorted({r["categoria"] for r in rows if r["categoria"]})
    return {
        "count": len(shown),
        "total": len(rows),
        "pois": shown,
        "categories": categories,
        "font": "Govern d'Andorra · dades obertes (POIS turisme Andorra)",
        "nota": (
            "Punts d'interès turístic oficials (esglésies, refugis, miradors, càmpings, "
            "parcs…), amb categoria, parròquia, altitud i coordenades. Dada oficial, mai "
            "inventada."
        ),
    }
