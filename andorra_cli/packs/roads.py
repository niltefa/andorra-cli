"""Roads & traffic pack — live cameras, snowplows and snow alerts.

Source: the Andorran government mobility API (``app.mobilitat.ad/api/v1``), which
is open and needs no key. Every response is a ``{"success": ..., "result": ...}``
envelope. Camera entries carry an animated GIF URL and coordinates, so they turn
straight into a map pin plus a live image.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..core import http

API_BASE = "https://app.mobilitat.ad/api/v1"


class MobilitatError(http.HttpError):
    """The mobility API returned an unsuccessful envelope."""


@dataclass(frozen=True, slots=True)
class Camera:
    id: int | None
    title: str
    lat: float | None
    lon: float | None
    gif_url: str
    category: int | None = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "lat": self.lat,
            "lon": self.lon,
            "gif_url": self.gif_url,
            "category": self.category,
        }


@dataclass(frozen=True, slots=True)
class Incident:
    id: int | None
    category: str
    severity: str
    title: str
    lat: float | None
    lon: float | None
    image: str
    important: bool

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "category": self.category,
            "severity": self.severity,
            "title": self.title,
            "lat": self.lat,
            "lon": self.lon,
            "image": self.image,
            "important": self.important,
        }


@dataclass(frozen=True, slots=True)
class Snowplow:
    lat: float | None
    lon: float | None
    heading: float | None = None
    speed: float | None = None

    def to_dict(self) -> dict:
        return {"lat": self.lat, "lon": self.lon, "heading": self.heading, "speed": self.speed}


@dataclass(frozen=True, slots=True)
class Route:
    """A monitored road corridor with its current travel time."""

    id: int | None
    origin: str
    destination: str
    minuts: int | None          # live, traffic-aware duration
    minuts_lliure: int | None   # typical / free-flow duration
    retard_min: int | None      # minuts - minuts_lliure (delay, may be negative)
    distancia_km: float | None
    transit: str                # "" / "fluid" / "dens" / "congestionat"
    actualitzat: str

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "origen": self.origin,
            "desti": self.destination,
            "minuts": self.minuts,
            "minuts_lliure": self.minuts_lliure,
            "retard_min": self.retard_min,
            "distancia_km": self.distancia_km,
            "transit": self.transit,
            "actualitzat": self.actualitzat,
        }


@dataclass(frozen=True, slots=True)
class SnowPhase:
    """An active road snow phase (``FASE NEGRA`` …) and how many stretches are in it."""

    fase: str
    color: str
    trams: int

    def to_dict(self) -> dict:
        return {"fase": self.fase, "color": self.color, "trams": self.trams}


def _to_float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _result(payload: dict):
    if not payload.get("success"):
        raise MobilitatError("app.mobilitat.ad returned an unsuccessful response")
    return payload.get("result")


def parse_cameras(payload: dict) -> list[Camera]:
    """Parse the ``/cameras`` envelope into :class:`Camera` objects."""
    cameras: list[Camera] = []
    for c in _result(payload) or []:
        cameras.append(
            Camera(
                id=c.get("id"),
                title=c.get("title", ""),
                lat=_to_float(c.get("lat")),
                lon=_to_float(c.get("lng")),
                gif_url=c.get("url_gif", ""),
                category=c.get("category_id"),
            )
        )
    return cameras


def cameras(
    *,
    query: str | None = None,
    limit: int = 30,
    client: http.HttpClient | None = None,
) -> list[Camera]:
    """List live traffic cameras, optionally filtered by title text."""
    client = client or http.default_client
    found = parse_cameras(client.get_json(f"{API_BASE}/cameras"))
    if query:
        needle = query.lower()
        found = [c for c in found if needle in c.title.lower()]
    return found[: max(0, limit)]


def parse_incidents(payload: dict) -> list[Incident]:
    """Parse the ``/incidents/ca`` envelope (roadworks, accidents, queues…)."""
    incidents_out: list[Incident] = []
    for it in _result(payload) or []:
        category = it.get("category") or {}
        incidents_out.append(
            Incident(
                id=it.get("id"),
                category=category.get("title", ""),
                severity=category.get("classification", ""),
                title=it.get("title", ""),
                lat=_to_float(it.get("lat")),
                lon=_to_float(it.get("lng")),
                image=it.get("image", ""),
                important=bool(it.get("important")),
            )
        )
    return incidents_out


def incidents(*, client: http.HttpClient | None = None) -> list[Incident]:
    """Current road incidents in Andorra (roadworks, accidents, queues, closures)."""
    client = client or http.default_client
    return parse_incidents(client.get_json(f"{API_BASE}/incidents/ca"))


def parse_snowplows(payload: dict) -> list[Snowplow]:
    """Parse the ``/llevaneus`` envelope into :class:`Snowplow` objects."""
    plows: list[Snowplow] = []
    for s in _result(payload) or []:
        plows.append(
            Snowplow(
                lat=_to_float(s.get("lat", s.get("latitude"))),
                lon=_to_float(s.get("lng", s.get("longitude"))),
                heading=_to_float(s.get("heading")),
                speed=_to_float(s.get("speed")),
            )
        )
    return plows


def snowplows(*, client: http.HttpClient | None = None) -> list[Snowplow]:
    """Current snowplow positions (empty when none are out)."""
    client = client or http.default_client
    return parse_snowplows(client.get_json(f"{API_BASE}/llevaneus"))


def snow_alert(*, client: http.HttpClient | None = None) -> bool:
    """Whether a snow alert is currently active in Andorra."""
    client = client or http.default_client
    return bool(_result(client.get_json(f"{API_BASE}/nevadesactive")))


def _minuts(seconds) -> int | None:
    """Whole minutes from a seconds value, or ``None`` when not numeric."""
    if not isinstance(seconds, (int, float)):
        return None
    return round(seconds / 60)


def _transit_label(traffic, free) -> str:
    """Traffic state from live vs free-flow duration (our transparent derivation)."""
    if not isinstance(traffic, (int, float)) or not isinstance(free, (int, float)) or free <= 0:
        return ""
    ratio = traffic / free
    if ratio <= 1.15:
        return "fluid"
    if ratio <= 1.4:
        return "dens"
    return "congestionat"


def parse_routes(payload: dict) -> list[Route]:
    """Parse the ``/routes`` envelope into :class:`Route` objects (travel times).

    Each corridor carries a live (traffic-aware) duration and a typical one; the
    delay and a transit label are derived from them, never invented.
    """
    routes: list[Route] = []
    for r in _result(payload) or []:
        free = r.get("current_duration")
        traffic = r.get("current_duration_traffic")
        minuts = _minuts(traffic)
        minuts_free = _minuts(free)
        retard = minuts - minuts_free if minuts is not None and minuts_free is not None else None
        distance = r.get("distance")
        km = round(distance / 1000, 1) if isinstance(distance, (int, float)) else None
        routes.append(
            Route(
                id=r.get("id"),
                origin=r.get("title_init", ""),
                destination=r.get("title_final", ""),
                minuts=minuts,
                minuts_lliure=minuts_free,
                retard_min=retard,
                distancia_km=km,
                transit=_transit_label(traffic, free),
                actualitzat=r.get("current_last_update", ""),
            )
        )
    routes.sort(key=lambda r: (r.origin.lower(), r.destination.lower()))
    return routes


def travel_times(
    *,
    query: str | None = None,
    limit: int = 40,
    client: http.HttpClient | None = None,
) -> list[Route]:
    """Live travel times on Andorra's monitored road corridors.

    Optional *query* keeps corridors whose origin or destination contains the text
    (e.g. ``"pas de la casa"``). Source: the government mobility API.
    """
    client = client or http.default_client
    found = parse_routes(client.get_json(f"{API_BASE}/routes"))
    if query:
        needle = query.lower()
        found = [r for r in found if needle in r.origin.lower() or needle in r.destination.lower()]
    return found[: max(0, limit)]


def parse_snow_phases(payload: dict) -> list[SnowPhase]:
    """Parse the ``/nevades`` envelope into active snow phases, counting stretches."""
    counts: dict[tuple[str, str], int] = {}
    for n in _result(payload) or []:
        colour = n.get("nevades_color") or {}
        key = (colour.get("name") or "", colour.get("color") or "")
        counts[key] = counts.get(key, 0) + 1
    phases = [SnowPhase(fase=name, color=color, trams=trams) for (name, color), trams in counts.items()]
    phases.sort(key=lambda p: (-p.trams, p.fase))
    return phases


def snow_phases(*, client: http.HttpClient | None = None) -> list[SnowPhase]:
    """Active road snow phases right now (empty when there are none)."""
    client = client or http.default_client
    return parse_snow_phases(client.get_json(f"{API_BASE}/nevades"))


@dataclass(frozen=True, slots=True)
class Point:
    """A mobility point of interest (car park, EV charger, bike point, health)."""

    id: int | None
    title: str
    text: str
    category_id: int | None
    category: str
    lat: float | None
    lon: float | None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "text": self.text,
            "category_id": self.category_id,
            "category": self.category,
            "lat": self.lat,
            "lon": self.lon,
        }


def parse_points(payload: dict) -> list[Point]:
    """Parse the ``/points/ca`` envelope into :class:`Point` objects."""
    out: list[Point] = []
    for p in _result(payload) or []:
        category = p.get("category") or {}
        out.append(
            Point(
                id=p.get("id"),
                title=p.get("title", ""),
                text=p.get("text") or "",
                category_id=p.get("category_id"),
                category=category.get("title", ""),
                lat=_to_float(p.get("lat")),
                lon=_to_float(p.get("lng")),
            )
        )
    return out


def points(*, category: int | None = None, client: http.HttpClient | None = None) -> list[Point]:
    """Mobility points of interest from the government API, optionally one category.

    Category ids: 1 hospital, 4 primary-care centres, 5 EV charging points,
    7 public car parks, 8 bike points (Cicland).
    """
    client = client or http.default_client
    found = parse_points(client.get_json(f"{API_BASE}/points/ca"))
    if category is not None:
        found = [p for p in found if p.category_id == category]
    return found
