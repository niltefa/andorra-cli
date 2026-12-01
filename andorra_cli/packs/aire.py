"""Aire pack — air quality & UV via the Open-Meteo Air Quality API (no key).

Like :mod:`weather`, this uses Open-Meteo (free, no registration, stable JSON),
here its CAMS-backed air-quality endpoint, so Andorra gets a live European Air
Quality Index (EAQI), the main pollutants and the UV index without any gated API.
Pure parser + an orchestrator that takes an injectable ``client``.
"""
from __future__ import annotations

from urllib.parse import urlencode

from ..core import http
from .weather import DEFAULT_COORDS, PLACES

AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

#: Current fields we request from the API.
CURRENT_FIELDS: tuple[str, ...] = (
    "european_aqi",
    "pm2_5",
    "pm10",
    "nitrogen_dioxide",
    "ozone",
    "sulphur_dioxide",
    "carbon_monoxide",
    "uv_index",
)

#: European AQI bands as ``(upper_bound, label, health advice)``. A value below the
#: bound falls in that band; anything at/above the last bound is "extremely poor".
AQI_BANDS: tuple[tuple[int, str, str], ...] = (
    (20, "Bona", "Qualitat de l'aire bona; ideal per a l'activitat a l'aire lliure."),
    (40, "Raonable", "Qualitat acceptable; sense risc per a la majoria."),
    (60, "Moderada", "Els grups sensibles poden notar molèsties lleus."),
    (80, "Pobra", "Els grups sensibles haurien de reduir l'esforç intens a l'exterior."),
    (100, "Molt pobra", "Eviteu l'esforç intens a l'exterior si sou sensibles."),
)
AQI_EXTREME: tuple[str, str] = (
    "Extremadament pobra",
    "Eviteu l'activitat a l'exterior; afecta tothom.",
)


def _band(aqi: float | None) -> tuple[str, str]:
    """``(label, advice)`` for a European AQI value (``None`` → unknown)."""
    if aqi is None:
        return "Desconeguda", "Sense dades de qualitat de l'aire ara mateix."
    for upper, label, advice in AQI_BANDS:
        if aqi < upper:
            return label, advice
    return AQI_EXTREME


def _resolve(place: str | None) -> tuple[str, tuple[float, float]]:
    """Resolve *place* to ``(display_name, coords)``; unknown → Andorra la Vella."""
    if place:
        key = place.lower().strip()
        if key in PLACES:
            return place, PLACES[key]
    return "Andorra la Vella", DEFAULT_COORDS


def build_url(coords: tuple[float, float]) -> str:
    """Air-quality API URL for *coords*."""
    query = urlencode(
        {
            "latitude": coords[0],
            "longitude": coords[1],
            "current": ",".join(CURRENT_FIELDS),
            "timezone": "Europe/Andorra",
        }
    )
    return f"{AIR_QUALITY_URL}?{query}"


def parse(payload: dict) -> dict:
    """Turn an air-quality payload into a normalized dict (pure)."""
    current = payload.get("current") or {}
    aqi = current.get("european_aqi")
    label, advice = _band(aqi)
    return {
        "aqi": aqi,
        "nivell": label,
        "consell": advice,
        "pm2_5": current.get("pm2_5"),
        "pm10": current.get("pm10"),
        "no2": current.get("nitrogen_dioxide"),
        "o3": current.get("ozone"),
        "so2": current.get("sulphur_dioxide"),
        "co": current.get("carbon_monoxide"),
        "uv": current.get("uv_index"),
        "hora": current.get("time"),
        "font": "Open-Meteo (CAMS)",
    }


def qualitat_aire(
    place: str | None = None,
    *,
    coords: tuple[float, float] | None = None,
    client: http.HttpClient | None = None,
) -> dict:
    """Live air quality (European AQI, pollutants, UV) for a place in Andorra."""
    client = client or http.HttpClient()
    if coords is None:
        name, coords = _resolve(place)
    else:
        name = place or "Andorra"
    data = parse(client.get_json(build_url(coords)))
    data["lloc"] = name
    data["coords"] = {"lat": coords[0], "lon": coords[1]}
    return data


#: Pollen types the API serves for Europe, with Catalan labels.
POLLEN_FIELDS: tuple[str, ...] = (
    "alder_pollen",
    "birch_pollen",
    "grass_pollen",
    "mugwort_pollen",
    "olive_pollen",
    "ragweed_pollen",
)
POLLEN_LABELS: dict[str, str] = {
    "alder_pollen": "Vern",
    "birch_pollen": "Bedoll",
    "grass_pollen": "Gramínies",
    "mugwort_pollen": "Artemisia",
    "olive_pollen": "Olivera",
    "ragweed_pollen": "Ambròsia",
}


def _pollen_level(value: float | None) -> str:
    """Indicative Catalan level for a pollen concentration (grains/m³)."""
    if value is None:
        return "Desconeguda"
    if value <= 0:
        return "Nul·la"
    if value < 10:
        return "Baixa"
    if value < 30:
        return "Moderada"
    if value < 100:
        return "Alta"
    return "Molt alta"


def build_pollen_url(coords: tuple[float, float]) -> str:
    """Pollen API URL for *coords*."""
    query = urlencode(
        {
            "latitude": coords[0],
            "longitude": coords[1],
            "current": ",".join(POLLEN_FIELDS),
            "timezone": "Europe/Andorra",
        }
    )
    return f"{AIR_QUALITY_URL}?{query}"


def parse_pollen(payload: dict) -> dict:
    """Normalize a pollen payload: per-type values/levels + overall level (pure)."""
    current = payload.get("current") or {}
    pollens: list[dict] = []
    highest: float | None = None
    for field in POLLEN_FIELDS:
        value = current.get(field)
        if value is None:
            continue
        pollens.append(
            {
                "tipus": field,
                "label": POLLEN_LABELS[field],
                "valor": value,
                "nivell": _pollen_level(value),
            }
        )
        if highest is None or value > highest:
            highest = value
    return {
        "pollens": pollens,
        "nivell": _pollen_level(highest),
        "hora": current.get("time"),
        "font": "Open-Meteo (CAMS)",
    }


def pollen(
    place: str | None = None,
    *,
    coords: tuple[float, float] | None = None,
    client: http.HttpClient | None = None,
) -> dict:
    """Live pollen levels (grass, birch, alder, olive, mugwort, ragweed) in Andorra."""
    client = client or http.HttpClient()
    if coords is None:
        name, coords = _resolve(place)
    else:
        name = place or "Andorra"
    data = parse_pollen(client.get_json(build_pollen_url(coords)))
    data["lloc"] = name
    data["coords"] = {"lat": coords[0], "lon": coords[1]}
    return data
