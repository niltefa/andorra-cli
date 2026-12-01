"""Espais pack — Andorra's protected natural spaces.

Source: the Govern's open "Espais protegits" map service on ``sig.govern.ad`` (IDE):
the officially protected natural areas — the Comapedrosa and Sorteny natural parks
and the Madriu-Perafita-Claror valley (a UNESCO World Heritage cultural landscape),
each a polygon layer with its declaration reference and surface. This pack both
lists them and, given a point, says which protected space it falls in (via the map
service's ``identify`` operation). Official data, never invented.
"""
from __future__ import annotations

import json
from urllib.parse import quote

from ..core import http

MAPSERVER = "https://sig.govern.ad/server/rest/services/IDE/Espais_protegits/MapServer"


def _clean(value) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


def _area_km2(attrs: dict) -> float | None:
    """Surface in km² from whichever area field the layer carries (stored in m²)."""
    for key, value in (attrs or {}).items():
        if "area" in key.lower() and isinstance(value, (int, float)) and value > 0:
            return round(value / 1_000_000, 1)
    return None


def metadata_url() -> str:
    return f"{MAPSERVER}?f=json"


def layer_query_url(layer_id: int) -> str:
    return f"{MAPSERVER}/{int(layer_id)}/query?where=1%3D1&outFields=*&returnGeometry=false&f=json"


def identify_url(lat: float, lon: float, *, tolerance: int = 2) -> str:
    """Identify URL for every protected-space layer at a point."""
    geom = quote(json.dumps({"x": lon, "y": lat, "spatialReference": {"wkid": 4326}}))
    d = 0.02
    extent = f"{lon - d},{lat - d},{lon + d},{lat + d}"
    return (
        f"{MAPSERVER}/identify?geometry={geom}&geometryType=esriGeometryPoint&sr=4326"
        f"&layers=all&tolerance={int(tolerance)}&mapExtent={extent}"
        f"&imageDisplay=800,800,96&returnGeometry=false&f=json"
    )


def parse_espai(nom: str | None, attrs: dict) -> dict:
    """One protected space from its layer name + feature attributes (pure)."""
    return {
        "nom": _clean(nom),
        "descripcio": _clean(attrs.get("DESCRIP")) or _clean(attrs.get("NOMEIN")),
        "area_km2": _area_km2(attrs),
        "referencia": _clean(attrs.get("OBSERVACIO")),
    }


def parse_al_punt(payload: dict) -> list[str]:
    """Distinct protected-space names an identify payload reports at the point."""
    noms: list[str] = []
    seen: set[str] = set()
    for result in payload.get("results", []) or []:
        nom = _clean(result.get("layerName"))
        if nom and nom not in seen:
            seen.add(nom)
            noms.append(nom)
    return noms


def llista(*, client: http.HttpClient | None = None) -> dict:
    """List Andorra's protected natural spaces, with surface and declaration reference."""
    client = client or http.default_client
    meta = client.get_json(metadata_url())
    espais: list[dict] = []
    for layer in meta.get("layers", []) or []:
        features = client.get_json(layer_query_url(layer.get("id"))).get("features", []) or []
        attrs = features[0].get("attributes", {}) if features else {}
        espais.append(parse_espai(layer.get("name"), attrs))
    espais.sort(key=lambda e: (e["nom"] or "").lower())
    return {
        "count": len(espais),
        "espais": espais,
        "font": "Govern d'Andorra · dades obertes (Espais protegits, IDE)",
        "nota": (
            "Espais naturals protegits d'Andorra (parcs naturals del Comapedrosa i "
            "Sorteny; Vall del Madriu-Perafita-Claror, patrimoni mundial UNESCO). Per "
            "saber si un punt hi és a dins, passa lat i lon. Dada oficial, mai inventada."
        ),
    }


def al_punt(lat: float, lon: float, *, client: http.HttpClient | None = None) -> dict:
    """Which protected natural space(s) a point falls in (empty when none)."""
    client = client or http.default_client
    noms = parse_al_punt(client.get_json(identify_url(lat, lon)))
    return {
        "dins": bool(noms),
        "lat": lat,
        "lon": lon,
        "espais": noms,
        "font": "Govern d'Andorra · dades obertes (Espais protegits, IDE)",
        "nota": (
            "El punt és dins d'un espai natural protegit." if noms
            else "El punt no és dins de cap espai natural protegit conegut."
        ),
    }


def espais_protegits(
    lat: float | None = None,
    lon: float | None = None,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Protected natural spaces: the list, or — with *lat*/*lon* — which one a point is in."""
    if lat is not None and lon is not None:
        return al_punt(lat, lon, client=client)
    return llista(client=client)
