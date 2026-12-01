"""Weather pack — forecasts from the Servei Meteorològic Nacional (meteo.ad).

meteo.ad exposes a JSON forecast API, but access is granted per fixed IP after a
short request form (their Open Data survey). Until an IP is whitelisted the API
returns ``{"success": false, "error": "Acces denied"}``, which this pack surfaces
as :class:`MeteoAccessError` so the caller knows exactly what to do.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..core import http

FORECAST_URL = "https://www.meteo.ad/api/forecast"

#: Live station-observations feed (open; needs no IP whitelist, unlike the forecast).
OBS_URL = "https://www.meteo.ad/home/DadesActuals"


class MeteoAccessError(http.HttpError):
    """meteo.ad refused the request (the querying IP is not whitelisted)."""


@dataclass(frozen=True, slots=True)
class Forecast:
    source: str
    day: str | None
    temp_min: float | None
    temp_max: float | None
    sky: str | None
    raw: dict

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "day": self.day,
            "temp_min": self.temp_min,
            "temp_max": self.temp_max,
            "sky": self.sky,
        }


def _to_float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_forecast(payload: dict) -> list[Forecast]:
    """Parse a meteo.ad forecast envelope into :class:`Forecast` days."""
    if not payload.get("success"):
        raise MeteoAccessError(
            payload.get("error")
            or "meteo.ad access denied — register your IP via their Open Data form"
        )
    result = payload.get("result") or []
    if isinstance(result, dict):
        result = result.get("days") or [result]

    forecasts: list[Forecast] = []
    for day in result:
        forecasts.append(
            Forecast(
                source="meteo.ad",
                day=day.get("date") or day.get("day"),
                temp_min=_to_float(day.get("tempMin")),
                temp_max=_to_float(day.get("tempMax")),
                sky=day.get("sky") or day.get("state"),
                raw=day,
            )
        )
    return forecasts


def forecast(*, url: str = FORECAST_URL, client: http.HttpClient | None = None) -> list[Forecast]:
    """Fetch and parse the meteo.ad forecast (requires a whitelisted IP)."""
    client = client or http.default_client
    return parse_forecast(client.get_json(url))


# ---------------------------------------------- live station observations ---
_ALT_RE = re.compile(r"\((\d+)\s*m\)")
_HORA_RE = re.compile(r"(\d{1,2}:\d{2})\s*\(UTC\)")
_NUM_RE = re.compile(r"-?\d+(?:\.\d+)?")


@dataclass(frozen=True, slots=True)
class Station:
    """A live reading from one national weather station."""

    id: str
    nom: str
    altitud_m: int | None
    temperatura_c: float | None
    humitat_pct: int | None
    vent: str | None
    hora_utc: str | None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "nom": self.nom,
            "altitud_m": self.altitud_m,
            "temperatura_c": self.temperatura_c,
            "humitat_pct": self.humitat_pct,
            "vent": self.vent,
            "hora_utc": self.hora_utc,
        }


def _first_number(text) -> float | None:
    """The first number in a value cell (``4.0ºC`` -> 4.0, ``59%`` -> 59.0)."""
    match = _NUM_RE.search(text or "")
    return float(match.group()) if match else None


def _altitud(tooltip: str) -> int | None:
    match = _ALT_RE.search(tooltip or "")
    return int(match.group(1)) if match else None


def _hora(tooltip: str) -> str | None:
    match = _HORA_RE.search(tooltip or "")
    return f"{match.group(1)} (UTC)" if match else None


def _by_id(rows) -> dict:
    """Map station id -> its value cell, for well-formed rows."""
    return {r[0]: r[4] for r in rows if isinstance(r, list) and len(r) > 4}


def obs_url(pestanya: int) -> str:
    """The observations URL for one variable tab (0 temp, 4 wind, 6 humidity)."""
    return f"{OBS_URL}?idioma=0&pestanya={pestanya}"


def parse_estacions(temp_rows, humitat_rows, vent_rows) -> list[Station]:
    """Merge the temperature/humidity/wind observation tabs into live stations.

    Each tab is a list of ``[id, tooltip, name, css, value, graph, active]`` rows;
    stations are keyed by id, sorted by altitude (highest first). Pure function.
    """
    humitat = _by_id(humitat_rows)
    vent = _by_id(vent_rows)
    stations: list[Station] = []
    for row in temp_rows:
        if not isinstance(row, list) or len(row) <= 4:
            continue
        sid = row[0]
        humitat_value = _first_number(humitat.get(sid))
        vent_value = (vent.get(sid) or "").strip()
        stations.append(
            Station(
                id=sid,
                nom=row[2],
                altitud_m=_altitud(row[1]),
                temperatura_c=_first_number(row[4]),
                humitat_pct=int(humitat_value) if humitat_value is not None else None,
                vent=vent_value or None,
                hora_utc=_hora(row[1]),
            )
        )
    stations.sort(key=lambda s: (-(s.altitud_m or 0), s.nom.lower()))
    return stations


def estacions(*, client: http.HttpClient | None = None) -> list[Station]:
    """Live readings from the national weather stations (meteo.ad, open feed).

    Temperature, humidity and wind per station, with altitude and observation time.
    Unlike :func:`forecast`, this observations feed needs no IP whitelist.
    """
    client = client or http.default_client
    temp = client.get_json(obs_url(0))
    humitat = client.get_json(obs_url(6))
    vent = client.get_json(obs_url(4))
    return parse_estacions(temp, humitat, vent)
