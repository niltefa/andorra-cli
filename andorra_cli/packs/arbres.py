"""Arbres pack — Andorra's registry of singular (protected) trees.

Source: the Govern's open "Arbres singulars" hosted feature layer on
``sig.govern.ad`` (no key). ~269 notable trees protected as natural monuments,
each with its location, parish, the reason it is listed, approximate age,
height (m) and trunk girth (cm). This pack returns them as-is — including the
official note when a tree has since been felled. Never invented.
"""
from __future__ import annotations

import unicodedata
from urllib.parse import quote

from ..core import http

LAYER = (
    "https://sig.govern.ad/server/rest/services/Hosted/"
    "Arbres_singulars_20170331/FeatureServer/0"
)


def _fold(text: str) -> str:
    """Lowercase + strip accents, for forgiving substring matching."""
    norm = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in norm if unicodedata.category(c) != "Mn")


def _clean(value) -> str | None:
    """Trim a string field (collapsing whitespace); blank becomes ``None``."""
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


def _num(value) -> float | int | None:
    """A positive number field, or ``None`` when absent/zero/non-numeric."""
    if not isinstance(value, (int, float)):
        return None
    if value <= 0:
        return None
    return value


def build_query(*, where: str = "1=1", limit: int = 400) -> str:
    """ArcGIS query URL for the trees layer, asking for WGS84 geometry."""
    return (
        f"{LAYER}/query?where={quote(where)}"
        f"&outFields=*&outSR=4326&returnGeometry=true"
        f"&resultRecordCount={int(limit)}&f=json"
    )


def parse_arbres(payload: dict) -> list[dict]:
    """Turn the feature payload into singular-tree dicts (pure function).

    Each item is ``{nom, toponimia, parroquia, rao, edat, alcada_m, perimetre_cm,
    lat, lon}``. A tree with no name falls back to its toponym; entries without a
    place or coordinates are dropped; sorted by parish then place.
    """
    rows: list[dict] = []
    for feature in payload.get("features", []) or []:
        attrs = feature.get("attributes", {})
        geom = feature.get("geometry") or {}
        toponimia = _clean(attrs.get("toponímia"))
        name = _clean(attrs.get("nom")) or toponimia
        lat, lon = geom.get("y"), geom.get("x")
        if not name or lat is None or lon is None:
            continue
        rows.append(
            {
                "nom": name,
                "toponimia": toponimia,
                "parroquia": _clean(attrs.get("parròquia")),
                "rao": _clean(attrs.get("raó")),
                "edat": _clean(attrs.get("edat")),
                "alcada_m": _num(attrs.get("alçada")),
                "perimetre_cm": _num(attrs.get("perímetre")),
                "lat": lat,
                "lon": lon,
            }
        )
    rows.sort(key=lambda r: ((r["parroquia"] or "").lower(), r["nom"].lower()))
    return rows


def arbres(
    *,
    parroquia: str | None = None,
    query: str | None = None,
    limit: int = 40,
    client: http.HttpClient | None = None,
) -> dict:
    """Andorra's singular (protected) trees (Govern open data).

    Filter by *parroquia* and/or a free-text *query* over the name or toponym —
    accent-insensitive. Each tree carries why it is listed, its approximate age,
    height and trunk girth.
    """
    client = client or http.default_client
    rows = parse_arbres(client.get_json(build_query(limit=400)))
    if parroquia:
        needle = _fold(parroquia)
        rows = [r for r in rows if r["parroquia"] and needle in _fold(r["parroquia"])]
    if query:
        needle = _fold(query)
        rows = [r for r in rows if needle in _fold(r["nom"]) or (r["toponimia"] and needle in _fold(r["toponimia"]))]
    shown = rows[: max(0, limit)]
    return {
        "count": len(shown),
        "total": len(rows),
        "arbres": shown,
        "font": "Govern d'Andorra · dades obertes (Arbres singulars)",
        "nota": (
            "Arbres singulars protegits com a monuments naturals, amb la raó de "
            "catalogació, edat aproximada, alçada (m) i perímetre (cm). Dada oficial "
            "del 2017; alguns exemplars poden haver estat talats (consta a la raó)."
        ),
    }
