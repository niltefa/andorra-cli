"""Mountain / snow forecast pack — via Open-Meteo (no API key, no registration).

Andorra is a mountain country: in winter what residents and drivers need is the
**freezing level** (cota de neu), the **snowfall forecast** and the current
**snow depth**, by elevation. Open-Meteo serves these fields freely for any
coordinate, which sidesteps the meteo.ad IP wall (same source family as the
``weather`` pack).

Honesty: coordinates and approximate altitudes for the mountain points are
labelled as approximate; all numeric values come straight from Open-Meteo. The
avalanche danger level is never inferred here — that stays in :mod:`allaus`
(official link-out).
"""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlencode

from ..core import http
from . import weather

OPEN_METEO_URL = weather.OPEN_METEO_URL

#: Notable places with approximate (lat, lon, altitude in metres). Parish towns
#: plus the main ski / high-mountain points. Altitudes are the usual town/base
#: elevations; coordinates are approximate point lookups.
LLOCS: dict[str, tuple[float, float, int]] = {
    "andorra la vella": (42.5063, 1.5218, 1023),
    "escaldes-engordany": (42.5100, 1.5340, 1050),
    "encamp": (42.5360, 1.5830, 1270),
    "canillo": (42.5667, 1.5997, 1530),
    "la massana": (42.5450, 1.5150, 1230),
    "ordino": (42.5560, 1.5330, 1300),
    "sant julià de lòria": (42.4637, 1.4915, 920),
    "pas de la casa": (42.5425, 1.7333, 2050),
    "grau roig": (42.5406, 1.6956, 2100),
    "soldeu": (42.5766, 1.6672, 1800),
    "el tarter": (42.5793, 1.6560, 1710),
    "arcalís": (42.6327, 1.5178, 1940),
    "el serrat": (42.6186, 1.5200, 1600),
    "pal": (42.5486, 1.4876, 1550),
    "arinsal": (42.5722, 1.4857, 1550),
}

#: Default lookup point: Andorra la Vella.
DEFAULT = LLOCS["andorra la vella"]


def _to_float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def resolve(place: str | None) -> tuple[float, float, int | None]:
    """Return (lat, lon, altitude) for a named place, or Andorra la Vella."""
    if place:
        found = LLOCS.get(place.lower().strip())
        if found is not None:
            return found
    return DEFAULT


def build_url(lat: float, lon: float) -> str:
    """Open-Meteo URL for the snow / mountain fields plus a 5-day forecast."""
    return OPEN_METEO_URL + "?" + urlencode(
        {
            "latitude": lat,
            "longitude": lon,
            "current": (
                "temperature_2m,snowfall,snow_depth,"
                "freezing_level_height,weather_code"
            ),
            "daily": (
                "snowfall_sum,temperature_2m_max,temperature_2m_min,weather_code"
            ),
            "timezone": "Europe/Andorra",
            "forecast_days": 5,
        }
    )


@dataclass(frozen=True, slots=True)
class SnowDay:
    date: str
    snowfall_cm: float | None
    temp_min: float | None
    temp_max: float | None
    code: int | None
    description: str

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "snowfall_cm": self.snowfall_cm,
            "temp_min": self.temp_min,
            "temp_max": self.temp_max,
            "code": self.code,
            "description": self.description,
        }


def parse(payload: dict, *, altitude: int | None = None) -> dict:
    """Parse an Open-Meteo payload into ``{current, days}`` for snow.

    ``snow_depth`` is reported by Open-Meteo in metres; it is converted to
    centimetres. When ``altitude`` is known, ``current`` also carries
    ``neva`` — whether the freezing level sits at or below that altitude (so
    precipitation would fall as snow there).
    """
    raw = payload.get("current") or {}
    freezing = _to_float(raw.get("freezing_level_height"))
    depth_m = _to_float(raw.get("snow_depth"))
    code = raw.get("weather_code")
    current: dict = {
        "temp": _to_float(raw.get("temperature_2m")),
        "snowfall_cm": _to_float(raw.get("snowfall")),
        "snow_depth_cm": round(depth_m * 100, 1) if depth_m is not None else None,
        "cota_neu": freezing,
        "code": code,
        "description": weather.describe(code),
        "altitud": altitude,
    }
    if altitude is not None and freezing is not None:
        current["neva"] = freezing <= altitude

    daily = payload.get("daily") or {}
    times = daily.get("time") or []
    snow = daily.get("snowfall_sum") or []
    tmax = daily.get("temperature_2m_max") or []
    tmin = daily.get("temperature_2m_min") or []
    codes = daily.get("weather_code") or []

    days: list[dict] = []
    for i, date in enumerate(times):
        dcode = codes[i] if i < len(codes) else None
        days.append(
            SnowDay(
                date=date,
                snowfall_cm=_to_float(snow[i]) if i < len(snow) else None,
                temp_min=_to_float(tmin[i]) if i < len(tmin) else None,
                temp_max=_to_float(tmax[i]) if i < len(tmax) else None,
                code=dcode,
                description=weather.describe(dcode),
            ).to_dict()
        )
    return {"current": current, "days": days}


def meteo_muntanya(
    *,
    place: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
    client: http.HttpClient | None = None,
) -> dict:
    """Snow / mountain forecast for a place in Andorra.

    Returns the freezing level (cota de neu), current snow depth and a 5-day
    snowfall forecast. Pass ``place`` (parish or ski point) or explicit
    ``lat``/``lon``.
    """
    client = client or http.default_client
    altitude: int | None = None
    if lat is None or lon is None:
        lat, lon, altitude = resolve(place)
    return parse(client.get_json(build_url(lat, lon)), altitude=altitude)
