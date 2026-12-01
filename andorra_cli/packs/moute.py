"""Real-time buses pack — Mou-te's HAFAS backend (``feda.hafas.cloud``).

Mou-te (FEDA) runs a standard HAFAS "HCI" gateway. It authenticates with a fixed
app id (``nextgen``) and no user token, so the public real-time data is
reproducible: live vehicle positions (``JourneyGeoPos``), real-time departure
boards with delays (``StationBoard``) and stop search (``LocMatch``).

HAFAS coordinates are degrees × 1e6 (x = longitude, y = latitude). Times are
``[days]HHMMSS`` strings. Line names live in ``res.common.prodL`` and are
referenced by ``prodX``.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..core import http

GATE_URL = "https://feda.hafas.cloud/gate"
_QUERY = (
    "?hciVersion=1.85&hciClientType=IPH&hciClientVersion=5000000"
    "&aid=nextgen&hciMethod="
)

_CLIENT = {
    "type": "IPH",
    "id": "HAFAS",
    "l": "",
    "name": "mou-te",
    "os": "iOS 17",
    "ua": "mou-te/5.0.0 (iPhone)",
    "v": 5000000,
}

#: Bounding rectangle covering Andorra, in HAFAS coordinates.
ANDORRA_RECT = {
    "llCrd": {"x": 1392000, "y": 42420000},
    "urCrd": {"x": 1790000, "y": 42660000},
}

#: A dedicated client: live data, longer timeout, never cached.
_client = http.HttpClient(timeout=20.0, cache_ttl=0)


class MouteError(http.HttpError):
    """The HAFAS gateway returned an error or an empty response."""


@dataclass(frozen=True, slots=True)
class LiveBus:
    line: str
    direction: str
    lat: float | None
    lon: float | None

    def to_dict(self) -> dict:
        return {"line": self.line, "direction": self.direction, "lat": self.lat, "lon": self.lon}


@dataclass(frozen=True, slots=True)
class Departure:
    line: str
    direction: str
    scheduled: str
    realtime: str | None
    delay_min: int | None

    def to_dict(self) -> dict:
        return {
            "line": self.line,
            "direction": self.direction,
            "scheduled": self.scheduled,
            "realtime": self.realtime,
            "delay_min": self.delay_min,
        }


@dataclass(frozen=True, slots=True)
class Stop:
    name: str
    lid: str
    lat: float | None
    lon: float | None

    def to_dict(self) -> dict:
        return {"name": self.name, "lid": self.lid, "lat": self.lat, "lon": self.lon}


def to_hafas(lat: float, lon: float) -> dict:
    """Degrees → HAFAS coordinate dict."""
    return {"x": round(lon * 1_000_000), "y": round(lat * 1_000_000)}


def _coord(obj) -> tuple[float | None, float | None]:
    if not isinstance(obj, dict):
        return None, None
    x, y = obj.get("x"), obj.get("y")
    if x is None or y is None:
        return None, None
    return y / 1_000_000, x / 1_000_000


def _split_time(value: str) -> tuple[int, str]:
    """Return ``(day_offset, HHMMSS)`` for a HAFAS time string."""
    value = str(value)
    days = int(value[:-6]) if len(value) > 6 else 0
    return days, value[-6:]


def _hhmm(value) -> str | None:
    """Format a HAFAS time as ``HH:MM`` (``+Nd`` when it rolls past midnight)."""
    if not value:
        return None
    days, hms = _split_time(value)
    out = f"{hms[0:2]}:{hms[2:4]}"
    return f"{out} +{days}d" if days else out


def _minutes(value) -> int | None:
    if not value:
        return None
    days, hms = _split_time(value)
    return days * 1440 + int(hms[0:2]) * 60 + int(hms[2:4])


def _envelope(method: str, req: dict) -> dict:
    return {
        "auth": {"type": "AID", "aid": "nextgen"},
        "client": _CLIENT,
        "lang": "ca",
        "ver": "1.85",
        "svcReqL": [{"req": req, "meth": method}],
    }


def _result(data: dict) -> dict:
    services = (data or {}).get("svcResL") or []
    if not services:
        raise MouteError("empty HAFAS response")
    service = services[0]
    err = service.get("err")
    if err and err != "OK":
        raise MouteError(service.get("errTxt") or err)
    return service.get("res") or {}


def _call(method: str, req: dict, client: http.HttpClient | None) -> dict:
    client = client or _client
    return _result(client.post_json(GATE_URL + _QUERY + method, _envelope(method, req)))


def _prod_name(res: dict, prod_x) -> str:
    prods = res.get("common", {}).get("prodL", [])
    if isinstance(prod_x, int) and 0 <= prod_x < len(prods):
        return prods[prod_x].get("name", "?")
    return "?"


@dataclass(frozen=True, slots=True)
class JourneyRoute:
    direction: str
    stops: list[dict]
    polyline: list[tuple[float, float]]

    def to_dict(self) -> dict:
        return {"direction": self.direction, "stops": self.stops, "polyline": self.polyline}


def _decode_polyline(enc: str) -> list[tuple[float, float]]:
    """Decode a HAFAS ``crdEncYX`` (Google-style, delta) polyline → ``[(lat, lon)]``."""
    coords: list[tuple[float, float]] = []
    index = lat = lon = 0
    length = len(enc)
    while index < length:
        for axis in range(2):
            shift = result = 0
            while True:
                byte = ord(enc[index]) - 63
                index += 1
                result |= (byte & 0x1F) << shift
                shift += 5
                if byte < 0x20:
                    break
            delta = ~(result >> 1) if (result & 1) else (result >> 1)
            if axis == 0:
                lat += delta
            else:
                lon += delta
        coords.append((lat / 1e5, lon / 1e5))
    return coords


def _geopos_req() -> dict:
    return {
        "jnyFltrL": [{"type": "PROD", "mode": "BIT", "value": "000000001"}],
        "rect": ANDORRA_RECT,
        "maxJny": 100,
        "perSize": 10000,
        "perStep": 2000,
        "zoom": 14,
    }


#: Central interchange used to find a scheduled journey when none is live.
_HUB_QUERY = "Estació Nacional"


def _match_jid(res: dict, needle: str) -> str | None:
    for jny in res.get("jnyL", []):
        if needle and needle in _prod_name(res, jny.get("prodX")).lower():
            return jny.get("jid")
    return None


def line_journey_id(line: str, *, client: http.HttpClient | None = None) -> str | None:
    """jid of a journey on *line*: a live one, else a scheduled one from a hub."""
    needle = line.lower().replace("bus", "").strip()
    live = _match_jid(_call("JourneyGeoPos", _geopos_req(), client), needle)
    if live:
        return live
    hubs = find_stops(_HUB_QUERY, limit=1, client=client)
    if hubs:
        board = _call("StationBoard", {"stbLoc": {"lid": hubs[0].lid}}, client)
        return _match_jid(board, needle)
    return None


def journey_details(jid: str, *, client: http.HttpClient | None = None) -> JourneyRoute:
    """Full route of a journey: its stops (with coordinates) and road geometry."""
    res = _call("JourneyDetails", {"jid": jid}, client)
    journey = res.get("journey") or {}
    locs = res.get("common", {}).get("locL", [])

    stops: list[dict] = []
    for stop in journey.get("stopL", []):
        loc_x = stop.get("locX")
        if isinstance(loc_x, int) and 0 <= loc_x < len(locs):
            loc = locs[loc_x]
            lat, lon = _coord(loc.get("crd"))
            if lat is not None:
                stops.append({"name": loc.get("name", ""), "lat": lat, "lon": lon})

    polyline: list[tuple[float, float]] = []
    poly_list = res.get("common", {}).get("polyL", [])
    for poly_x in (journey.get("polyG") or {}).get("polyXL", []):
        if 0 <= poly_x < len(poly_list):
            enc = poly_list[poly_x].get("crdEncYX")
            if enc:
                polyline.extend(_decode_polyline(enc))

    return JourneyRoute(direction=journey.get("dirTxt", ""), stops=stops, polyline=polyline)


def live_buses(*, client: http.HttpClient | None = None) -> list[LiveBus]:
    """Live bus positions across Andorra right now."""
    res = _call("JourneyGeoPos", _geopos_req(), client)
    buses: list[LiveBus] = []
    for jny in res.get("jnyL", []):
        lat, lon = _coord(jny.get("pos"))
        buses.append(
            LiveBus(
                line=_prod_name(res, jny.get("prodX")),
                direction=jny.get("dirTxt", ""),
                lat=lat,
                lon=lon,
            )
        )
    return buses


def service_alerts(*, client: http.HttpClient | None = None) -> list[dict]:
    """Current public-transport service disruptions (HAFAS HIM messages)."""
    res = _call("HimSearch", {"maxNum": 30}, client)
    return [
        {"title": m.get("head", ""), "text": m.get("text", ""), "priority": m.get("prio")}
        for m in res.get("msgL", [])
    ]


def find_stops(query: str, *, limit: int = 8, client: http.HttpClient | None = None) -> list[Stop]:
    """Search bus stops by name (needed to get a stop's ``lid``)."""
    req = {"input": {"loc": {"type": "S", "name": query}, "maxLoc": limit, "field": "S"}}
    res = _call("LocMatch", req, client)
    stops: list[Stop] = []
    for loc in res.get("match", {}).get("locL", []):
        lat, lon = _coord(loc.get("crd"))
        stops.append(Stop(name=loc.get("name", ""), lid=loc.get("lid", ""), lat=lat, lon=lon))
    return stops


@dataclass(frozen=True, slots=True)
class TripLeg:
    line: str
    direction: str
    origin: str
    destination: str
    dep: str | None
    arr: str | None

    def to_dict(self) -> dict:
        return {
            "line": self.line,
            "direction": self.direction,
            "origin": self.origin,
            "destination": self.destination,
            "dep": self.dep,
            "arr": self.arr,
        }


@dataclass(frozen=True, slots=True)
class Trip:
    duration: str | None
    departure: str | None
    arrival: str | None
    changes: int
    legs: list[dict]

    def to_dict(self) -> dict:
        return {
            "duration": self.duration,
            "departure": self.departure,
            "arrival": self.arrival,
            "changes": self.changes,
            "legs": self.legs,
        }


def _loc_name(res: dict, loc_x) -> str:
    locs = res.get("common", {}).get("locL", [])
    if isinstance(loc_x, int) and 0 <= loc_x < len(locs):
        return locs[loc_x].get("name", "?")
    return "?"


def _duration(value) -> str | None:
    if not value:
        return None
    hms = str(value)[-6:].rjust(6, "0")
    hours, mins = int(hms[0:2]), int(hms[2:4])
    return f"{hours}h {mins}min" if hours else f"{mins} min"


def plan_trip(
    origin: str,
    destination: str,
    *,
    limit: int = 3,
    client: http.HttpClient | None = None,
) -> list[Trip]:
    """Plan bus journeys from *origin* to *destination* (both resolved by name)."""
    origins = find_stops(origin, limit=1, client=client)
    dests = find_stops(destination, limit=1, client=client)
    if not origins or not dests:
        return []
    req = {
        "depLocL": [{"lid": origins[0].lid}],
        "arrLocL": [{"lid": dests[0].lid}],
        "jnyFltrL": [{"type": "PROD", "mode": "BIT", "value": "000000001"}],
        "getPasslist": False,
        "getPolyline": False,
    }
    res = _call("TripSearch", req, client)
    trips: list[Trip] = []
    for con in res.get("outConL", [])[: max(0, limit)]:
        legs: list[dict] = []
        for sec in con.get("secL", []):
            if sec.get("type") != "JNY":
                continue
            jny = sec.get("jny", {})
            dep, arr = sec.get("dep", {}), sec.get("arr", {})
            legs.append(
                TripLeg(
                    line=_prod_name(res, jny.get("prodX")),
                    direction=jny.get("dirTxt", ""),
                    origin=_loc_name(res, dep.get("locX")),
                    destination=_loc_name(res, arr.get("locX")),
                    dep=_hhmm(dep.get("dTimeR") or dep.get("dTimeS")),
                    arr=_hhmm(arr.get("aTimeR") or arr.get("aTimeS")),
                ).to_dict()
            )
        con_dep, con_arr = con.get("dep", {}), con.get("arr", {})
        trips.append(
            Trip(
                duration=_duration(con.get("dur")),
                departure=_hhmm(con_dep.get("dTimeR") or con_dep.get("dTimeS")),
                arrival=_hhmm(con_arr.get("aTimeR") or con_arr.get("aTimeS")),
                changes=con.get("chg", max(0, len(legs) - 1)),
                legs=legs,
            )
        )
    return trips


def station_board(lid: str, *, limit: int = 8, client: http.HttpClient | None = None) -> list[Departure]:
    """Real-time departures for a stop given its HAFAS ``lid``."""
    res = _call("StationBoard", {"stbLoc": {"lid": lid}}, client)
    departures: list[Departure] = []
    for jny in res.get("jnyL", [])[: max(0, limit)]:
        stop = jny.get("stbStop", {})
        sched = stop.get("dTimeS")
        real = stop.get("dTimeR")
        delay = None
        if sched is not None and real is not None:
            delay = _minutes(real) - _minutes(sched)
        departures.append(
            Departure(
                line=_prod_name(res, jny.get("prodX")),
                direction=jny.get("dirTxt", ""),
                scheduled=_hhmm(sched) or "",
                realtime=_hhmm(real),
                delay_min=delay,
            )
        )
    return departures
