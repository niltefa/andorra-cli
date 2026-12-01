"""Residus pack — recycling points and waste info for residents.

Each comú runs its own collection, and there is no clean open feed for the
door-to-door calendars, so we don't invent schedules. What we *can* give honestly:
the recycling drop-off points mapped in OpenStreetMap (open data), plus verified
official links for the national waste service and the deixalleria. OSM coverage is
partial — the official comú services are the authoritative source for schedules.
"""
from __future__ import annotations

from urllib.parse import quote

from ..core import http
from .places import ANDORRA_BBOX, OVERPASS_ENDPOINTS

_client = http.HttpClient(timeout=25.0, cache_ttl=600)

#: Catalan labels for the OSM ``recycling:*`` materials we surface.
MATERIALS: dict[str, str] = {
    "glass": "Vidre",
    "glass_bottles": "Vidre",
    "paper": "Paper",
    "cardboard": "Cartró",
    "plastic": "Plàstic",
    "plastic_packaging": "Envasos",
    "cans": "Llaunes",
    "clothes": "Roba",
    "shoes": "Calçat",
    "batteries": "Piles",
    "organic": "Orgànic",
    "waste": "Rebuig",
    "cooking_oil": "Oli de cuina",
    "scrap_metal": "Metall",
}

#: Verified official waste resources (links only; schedules live at the source).
RECURSOS: tuple[dict, ...] = (
    {
        "nom": "Govern · Sostenibilitat i medi ambient",
        "descripcio": "Informació oficial de residus, reciclatge i recollida.",
        "url": "https://www.sostenibilitat.ad/",
    },
    {
        "nom": "Comú d'Andorra la Vella · higiene i residus",
        "descripcio": "Servei d'higiene i calendari de recollida de la capital.",
        "url": "https://www.andorralavella.ad/",
    },
)


def build_query(*, bbox=ANDORRA_BBOX, limit: int = 300) -> str:
    """Overpass query for recycling drop-off points (nodes and areas)."""
    south, west, north, east = bbox
    return (
        "[out:json][timeout:25];"
        f'nwr["amenity"="recycling"]({south},{west},{north},{east});'
        f"out tags center {int(limit)};"
    )


def _materials(tags: dict) -> list[str]:
    """Catalan labels for every ``recycling:<material>=yes`` present, de-duplicated."""
    out: list[str] = []
    for key, value in tags.items():
        if key.startswith("recycling:") and value == "yes":
            label = MATERIALS.get(key.split(":", 1)[1])
            if label and label not in out:
                out.append(label)
    return out


def parse(payload: dict) -> list[dict]:
    """Turn a recycling Overpass payload into plain dicts (pure)."""
    out: list[dict] = []
    for element in payload.get("elements", []):
        tags = element.get("tags", {})
        center = element.get("center") or {}
        lat = element.get("lat", center.get("lat"))
        lon = element.get("lon", center.get("lon"))
        if lat is None or lon is None:
            continue
        kind = tags.get("recycling_type") or "container"
        out.append(
            {
                "nom": tags.get("name") or ("Deixalleria" if kind == "centre" else "Punt de reciclatge"),
                "tipus": "Deixalleria" if kind == "centre" else "Contenidors",
                "materials": _materials(tags),
                "parroquia": tags.get("addr:city"),
                "lat": lat,
                "lon": lon,
            }
        )
    out.sort(key=lambda r: (r["tipus"] != "Deixalleria", r["nom"].lower()))
    return out


def punts_reciclatge(
    *,
    client: http.HttpClient | None = None,
    limit: int = 300,
    endpoints: tuple[str, ...] = OVERPASS_ENDPOINTS,
) -> list[dict]:
    """Recycling drop-off points in Andorra from OpenStreetMap."""
    client = client or _client
    suffix = "?data=" + quote(build_query(limit=limit))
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
    return parse(payload)[: max(0, limit)]


def recursos() -> list[dict]:
    """Verified official waste/recycling resource links."""
    return [dict(r) for r in RECURSOS]
