"""Weather pack — forecast via Open-Meteo (no API key, no registration).

This sidesteps the meteo.ad access wall: Open-Meteo serves Andorra's forecast
freely. Weather codes are the WMO set, mapped to Catalan descriptions.
"""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlencode

from ..core import http

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

#: Default location: Andorra la Vella.
DEFAULT_COORDS = (42.5063, 1.5218)

#: Approximate coordinates per parish / notable place.
PLACES: dict[str, tuple[float, float]] = {
    "andorra la vella": (42.5063, 1.5218),
    "escaldes-engordany": (42.5100, 1.5340),
    "encamp": (42.5360, 1.5830),
    "canillo": (42.5667, 1.5997),
    "la massana": (42.5450, 1.5150),
    "ordino": (42.5560, 1.5330),
    "sant julià de lòria": (42.4637, 1.4915),
    "pas de la casa": (42.5425, 1.7333),
}

#: WMO weather interpretation codes → Catalan.
WMO: dict[int, str] = {
    0: "Clar",
    1: "Majorment clar",
    2: "Parcialment ennuvolat",
    3: "Ennuvolat",
    45: "Boira",
    48: "Boira amb gebre",
    51: "Plugim feble",
    53: "Plugim",
    55: "Plugim fort",
    61: "Pluja feble",
    63: "Pluja",
    65: "Pluja forta",
    66: "Pluja gelant",
    67: "Pluja gelant forta",
    71: "Neu feble",
    73: "Neu",
    75: "Neu forta",
    77: "Volves de neu",
    80: "Ruixats febles",
    81: "Ruixats",
    82: "Ruixats forts",
    85: "Ruixats de neu",
    86: "Ruixats de neu forts",
    95: "Tempesta",
    96: "Tempesta amb calamarsa",
    99: "Tempesta forta amb calamarsa",
}


def describe(code) -> str:
    """Catalan description for a WMO weather code."""
    return WMO.get(code, "—")


@dataclass(frozen=True, slots=True)
class Day:
    date: str
    temp_min: float | None
    temp_max: float | None
    code: int | None
    description: str

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "temp_min": self.temp_min,
            "temp_max": self.temp_max,
            "code": self.code,
            "description": self.description,
        }


def _to_float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def build_url(lat: float, lon: float) -> str:
    """Open-Meteo URL for the current weather plus a 5-day forecast."""
    return OPEN_METEO_URL + "?" + urlencode(
        {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,weather_code",
            "daily": "temperature_2m_max,temperature_2m_min,weather_code",
            "timezone": "Europe/Andorra",
            "forecast_days": 5,
        }
    )


def resolve_coords(place: str | None) -> tuple[float, float]:
    """Coordinates for a named place, or Andorra la Vella by default."""
    if not place:
        return DEFAULT_COORDS
    return PLACES.get(place.lower().strip(), DEFAULT_COORDS)


def parse(payload: dict) -> dict:
    """Parse an Open-Meteo payload into ``{current, days}``."""
    current_raw = payload.get("current") or {}
    current = {
        "temp": _to_float(current_raw.get("temperature_2m")),
        "code": current_raw.get("weather_code"),
        "description": describe(current_raw.get("weather_code")),
    }

    daily = payload.get("daily") or {}
    times = daily.get("time") or []
    tmax = daily.get("temperature_2m_max") or []
    tmin = daily.get("temperature_2m_min") or []
    codes = daily.get("weather_code") or []

    days: list[dict] = []
    for i, date in enumerate(times):
        code = codes[i] if i < len(codes) else None
        days.append(
            Day(
                date=date,
                temp_min=_to_float(tmin[i]) if i < len(tmin) else None,
                temp_max=_to_float(tmax[i]) if i < len(tmax) else None,
                code=code,
                description=describe(code),
            ).to_dict()
        )
    return {"current": current, "days": days}


def forecast(
    *,
    place: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
    client: http.HttpClient | None = None,
) -> dict:
    """Fetch the current weather and 5-day forecast for a place in Andorra."""
    client = client or http.default_client
    if lat is None or lon is None:
        lat, lon = resolve_coords(place)
    return parse(client.get_json(build_url(lat, lon)))
