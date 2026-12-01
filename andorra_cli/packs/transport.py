"""Transport pack — Andorra's free bus network, parsed from GTFS.

Andorra publishes no official real-time API, but the network is expressible as
GTFS (the open transit standard). This pack parses a GTFS feed (a zip of CSVs)
into stops, routes and departures. The feed URL is configurable; the parser is
the stable, standards-based core.
"""
from __future__ import annotations

import csv
import io
import zipfile
from dataclasses import dataclass, field

from ..core import http

#: Community GTFS feed for Andorra's bus network (refreshed weekly).
FEED_URL = (
    "https://raw.githubusercontent.com/hoermalmeister/andorra_gtfs/main/andorra_gtfs.zip"
)

#: The GTFS zip is ~270 KB and changes weekly, so fetch slowly and cache long.
_feed_client = http.HttpClient(timeout=30.0, cache_ttl=21600)  # 6 hours


@dataclass(frozen=True, slots=True)
class Stop:
    stop_id: str
    name: str
    lat: float | None = None
    lon: float | None = None

    def to_dict(self) -> dict:
        return {"stop_id": self.stop_id, "name": self.name, "lat": self.lat, "lon": self.lon}


@dataclass(frozen=True, slots=True)
class Departure:
    stop_id: str
    route: str
    trip_id: str
    time: str
    headsign: str | None = None

    def to_dict(self) -> dict:
        return {
            "stop_id": self.stop_id,
            "route": self.route,
            "trip_id": self.trip_id,
            "time": self.time,
            "headsign": self.headsign,
        }


@dataclass(frozen=True, slots=True)
class GtfsFeed:
    stops: dict[str, Stop]
    routes: dict[str, str]
    trips: dict[str, tuple[str, str | None]]
    stop_times: list[tuple[str, str, str]]
    #: ``shape_id -> [(lat, lon), …]`` road geometry (optional in a feed).
    shapes: dict[str, list[tuple[float, float]]] = field(default_factory=dict)
    #: ``trip_id -> shape_id`` so a trip's road geometry can be found.
    trip_shape: dict[str, str] = field(default_factory=dict)


def _to_float(value: str | None) -> float | None:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _read_csv(archive: zipfile.ZipFile, name: str) -> list[dict]:
    try:
        raw = archive.read(name)
    except KeyError:
        return []
    text = raw.decode("utf-8-sig", errors="replace")
    return list(csv.DictReader(io.StringIO(text)))


def load(zip_bytes: bytes) -> GtfsFeed:
    """Parse GTFS zip *bytes* into a :class:`GtfsFeed`."""
    archive = zipfile.ZipFile(io.BytesIO(zip_bytes))

    stops: dict[str, Stop] = {}
    for row in _read_csv(archive, "stops.txt"):
        stop_id = row.get("stop_id")
        if not stop_id:
            continue
        stops[stop_id] = Stop(
            stop_id=stop_id,
            name=row.get("stop_name", ""),
            lat=_to_float(row.get("stop_lat")),
            lon=_to_float(row.get("stop_lon")),
        )

    routes: dict[str, str] = {}
    for row in _read_csv(archive, "routes.txt"):
        route_id = row.get("route_id")
        if not route_id:
            continue
        routes[route_id] = (
            row.get("route_short_name") or row.get("route_long_name") or route_id
        )

    trips: dict[str, tuple[str, str | None]] = {}
    trip_shape: dict[str, str] = {}
    for row in _read_csv(archive, "trips.txt"):
        trip_id = row.get("trip_id")
        if not trip_id:
            continue
        trips[trip_id] = (row.get("route_id", ""), row.get("trip_headsign") or None)
        shape_id = row.get("shape_id")
        if shape_id:
            trip_shape[trip_id] = shape_id

    stop_times: list[tuple[str, str, str]] = []
    for row in _read_csv(archive, "stop_times.txt"):
        trip_id = row.get("trip_id")
        stop_id = row.get("stop_id")
        departure = row.get("departure_time")
        if trip_id and stop_id and departure:
            stop_times.append((trip_id, stop_id, departure))

    shapes_seq: dict[str, list[tuple[int, float, float]]] = {}
    for row in _read_csv(archive, "shapes.txt"):
        shape_id = row.get("shape_id")
        lat = _to_float(row.get("shape_pt_lat"))
        lon = _to_float(row.get("shape_pt_lon"))
        if not shape_id or lat is None or lon is None:
            continue
        try:
            seq = int(row.get("shape_pt_sequence") or 0)
        except ValueError:
            seq = 0
        shapes_seq.setdefault(shape_id, []).append((seq, lat, lon))
    shapes: dict[str, list[tuple[float, float]]] = {
        sid: [(lat, lon) for _s, lat, lon in sorted(pts)]
        for sid, pts in shapes_seq.items()
    }

    return GtfsFeed(
        stops=stops, routes=routes, trips=trips, stop_times=stop_times,
        shapes=shapes, trip_shape=trip_shape,
    )


def find_stops(feed: GtfsFeed, query: str) -> list[Stop]:
    """Return stops whose name contains *query* (case-insensitive)."""
    needle = query.lower()
    matches = [s for s in feed.stops.values() if needle in s.name.lower()]
    return sorted(matches, key=lambda s: s.name.lower())


def _route_id_for_line(feed: GtfsFeed, line: str) -> str | None:
    """Resolve a human line code (e.g. ``L3``) to its GTFS route_id."""
    want = line.strip().upper()
    for route_id, name in feed.routes.items():
        if name.strip().upper() == want or route_id.upper().endswith("_" + want):
            return route_id
    return None


def route_shape(feed: GtfsFeed, line: str) -> dict | None:
    """The full road geometry + ordered stops of a bus *line* from the GTFS feed.

    Works 24/7 (static schedule), unlike live positions. Picks the route's most
    complete trip (most stops) as representative. Returns ``None`` if the line or
    its geometry is unknown.
    """
    route_id = _route_id_for_line(feed, line)
    if route_id is None:
        return None
    trips_of = {tid for tid, (rid, _h) in feed.trips.items() if rid == route_id}
    if not trips_of:
        return None
    seq_by_trip: dict[str, list[str]] = {}
    for trip_id, sid, _dep in feed.stop_times:
        if trip_id in trips_of:
            seq_by_trip.setdefault(trip_id, []).append(sid)
    if not seq_by_trip:
        return None
    best = max(seq_by_trip, key=lambda t: len(seq_by_trip[t]))
    stops = []
    for sid in seq_by_trip[best]:
        stop = feed.stops.get(sid)
        if stop and stop.lat is not None and stop.lon is not None:
            stops.append({"name": stop.name, "lat": stop.lat, "lon": stop.lon})
    polyline = feed.shapes.get(feed.trip_shape.get(best, ""), [])
    return {
        "line": feed.routes.get(route_id, line).strip().upper(),
        "direction": feed.trips[best][1] or "",
        "stops": stops,
        "polyline": [[lat, lon] for lat, lon in polyline],
        "source": "gtfs",
    }


def next_departures(
    feed: GtfsFeed,
    stop_id: str,
    *,
    after: str = "00:00:00",
    limit: int = 10,
) -> list[Departure]:
    """Return the next departures from *stop_id* at or after *after* (HH:MM:SS)."""
    out: list[Departure] = []
    for trip_id, sid, departure in feed.stop_times:
        if sid != stop_id or departure < after:
            continue
        route_id, headsign = feed.trips.get(trip_id, ("", None))
        out.append(
            Departure(
                stop_id=stop_id,
                route=feed.routes.get(route_id, route_id),
                trip_id=trip_id,
                time=departure,
                headsign=headsign,
            )
        )
    out.sort(key=lambda d: d.time)
    return out[: max(0, limit)]


def load_from_url(url: str, *, client: http.HttpClient | None = None) -> GtfsFeed:
    """Download and parse a GTFS feed from an allowlisted *url*."""
    client = client or http.default_client
    return load(client.get(url))


def load_feed(*, client: http.HttpClient | None = None) -> GtfsFeed:
    """Download and parse Andorra's live GTFS feed (cached ~6h by the client)."""
    client = client or _feed_client
    return load(client.get(FEED_URL))
