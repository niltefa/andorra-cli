from __future__ import annotations

import io
import zipfile

from andorra_cli.packs import transport
from tests.conftest import FakeClient


def make_gtfs(include_trips: bool = True) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(
            "stops.txt",
            "stop_id,stop_name,stop_lat,stop_lon\n"
            "S1,Plaça,42.5,1.5\n"
            ",NoId,0,0\n"
            "S2,Estació,bad,1.6\n",
        )
        z.writestr(
            "routes.txt",
            "route_id,route_short_name,route_long_name\n"
            "R1,L1,Line 1\n"
            ",,\n"
            "R2,,Long Only\n",
        )
        if include_trips:
            z.writestr(
                "trips.txt",
                "trip_id,route_id,trip_headsign\n"
                "T1,R1,Pas de la Casa\n"
                ",R1,skip\n"
                "T2,R2,\n",
            )
        z.writestr(
            "stop_times.txt",
            "trip_id,stop_id,departure_time\n"
            "T1,S1,08:00:00\n"
            "T2,S1,07:30:00\n"
            "TX,S1,06:00:00\n"
            "T1,S2,08:10:00\n"
            ",S1,09:00:00\n",
        )
    return buf.getvalue()


def test_load_parses_entities():
    feed = transport.load(make_gtfs())
    assert set(feed.stops) == {"S1", "S2"}
    assert feed.stops["S2"].lat is None  # "bad" -> None
    assert feed.routes == {"R1": "L1", "R2": "Long Only"}
    assert feed.trips["T1"] == ("R1", "Pas de la Casa")
    assert feed.trips["T2"] == ("R2", None)
    assert feed.stops["S1"].to_dict()["name"] == "Plaça"


def test_missing_file_yields_empty():
    feed = transport.load(make_gtfs(include_trips=False))
    assert feed.trips == {}


def test_find_stops():
    feed = transport.load(make_gtfs())
    assert [s.stop_id for s in transport.find_stops(feed, "esta")] == ["S2"]


def test_next_departures_sorted_filtered_and_unknown_trip():
    feed = transport.load(make_gtfs())
    deps = transport.next_departures(feed, "S1")
    assert [d.time for d in deps] == ["06:00:00", "07:30:00", "08:00:00"]
    assert deps[0].route == ""  # TX trip unknown -> empty route
    assert deps[0].to_dict()["time"] == "06:00:00"
    assert deps[2].route == "L1"

    after = transport.next_departures(feed, "S1", after="07:00:00", limit=1)
    assert [d.time for d in after] == ["07:30:00"]


def test_load_from_url():
    client = FakeClient(body=make_gtfs())
    feed = transport.load_from_url("https://www.busos.ad/gtfs.zip", client=client)
    assert "S1" in feed.stops


def test_load_feed():
    feed = transport.load_feed(client=FakeClient(body=make_gtfs()))
    assert "S1" in feed.stops and feed.routes


def make_shapes_gtfs() -> bytes:
    """A feed exercising shapes.txt parsing and route_shape resolution."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(
            "stops.txt",
            "stop_id,stop_name,stop_lat,stop_lon\n"
            "A,Alfa,42.50,1.50\nB,Beta,42.60,1.60\nC,NoCoord,bad,1.70\n",
        )
        z.writestr(
            "routes.txt",
            "route_id,route_short_name,route_long_name\n"
            "ROUTE_L3,L3,Linia 3\n"
            "ROUTE_L7,setze,Set\n"      # name != code -> forces route_id suffix match
            "ROUTE_L8,L8,Eight\n"       # has a trip but no stop_times
            "ROUTE_L9,L9,Nine\n",       # no trips at all
        )
        z.writestr(
            "trips.txt",
            "trip_id,route_id,trip_headsign,shape_id\n"
            "T1,ROUTE_L3,Soldeu,shp1\n"
            "T2,ROUTE_L3,Soldeu,shp1\n"
            "T8,ROUTE_L8,,\n",          # no shape_id -> covers the 'no shape' branch
        )
        z.writestr(
            "stop_times.txt",
            "trip_id,stop_id,departure_time\n"
            "T1,A,08:00:00\nT1,B,08:05:00\nT1,C,08:10:00\nT2,A,09:00:00\n",
        )
        z.writestr(
            "shapes.txt",
            "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\n"
            "shp1,42.50,1.50,2\n"
            "shp1,42.49,1.49,1\n"
            "shp1,,1.60,3\n"            # missing lat -> skipped
            "shp1,42.60,1.60,bad\n",    # bad sequence -> seq 0 (ValueError branch)
        )
    return buf.getvalue()


def test_load_parses_shapes_and_trip_shape():
    feed = transport.load(make_shapes_gtfs())
    assert feed.trip_shape == {"T1": "shp1", "T2": "shp1"}  # T8 has none
    poly = feed.shapes["shp1"]
    assert len(poly) == 3  # the lat-less row dropped
    assert poly[0] == (42.60, 1.60)  # bad-seq row sorts first (seq 0)
    assert poly[-1] == (42.50, 1.50)  # seq 2 last


def test_route_id_for_line_name_suffix_and_none():
    feed = transport.load(make_shapes_gtfs())
    assert transport._route_id_for_line(feed, "L3") == "ROUTE_L3"   # by name
    assert transport._route_id_for_line(feed, "L7") == "ROUTE_L7"   # by route_id suffix
    assert transport._route_id_for_line(feed, "ZZ") is None


def test_route_shape_full():
    feed = transport.load(make_shapes_gtfs())
    r = transport.route_shape(feed, "l3")
    assert r["line"] == "L3" and r["direction"] == "Soldeu" and r["source"] == "gtfs"
    assert [s["name"] for s in r["stops"]] == ["Alfa", "Beta"]  # NoCoord skipped
    assert len(r["polyline"]) == 3 and r["polyline"][0] == [42.60, 1.60]


def test_route_shape_none_cases():
    feed = transport.load(make_shapes_gtfs())
    assert transport.route_shape(feed, "ZZ") is None          # unknown line
    assert transport.route_shape(feed, "L9") is None          # route with no trips
    assert transport.route_shape(feed, "L8") is None          # trips but no stop_times
