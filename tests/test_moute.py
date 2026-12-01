from __future__ import annotations

import pytest

from andorra_cli.packs import moute
from tests.conftest import FakeClient

# Fixtures mirror the real HAFAS responses captured from feda.hafas.cloud.
JGP = {
    "svcResL": [
        {
            "err": "OK",
            "res": {
                "common": {"prodL": [{"name": "Bus L5"}]},
                "jnyL": [
                    {"prodX": 0, "dirTxt": "Andorra la Vella", "pos": {"x": 1519555, "y": 42534268}},
                    {"prodX": 0, "dirTxt": "Sense pos"},
                ],
            },
        }
    ]
}

SB = {
    "svcResL": [
        {
            "res": {
                "common": {"prodL": [{"name": "Bus L5"}, {"name": "Bus L7"}]},
                "jnyL": [
                    {"prodX": 0, "dirTxt": "Arinsal", "stbStop": {"dTimeS": "220500", "dTimeR": "220900"}},
                    {"prodX": 1, "dirTxt": "Ordino", "stbStop": {"dTimeS": "221100"}},
                    {"prodX": 9, "dirTxt": "Nit", "stbStop": {"dTimeS": "01011300"}},
                ],
            }
        }
    ]
}

LM = {
    "svcResL": [
        {
            "res": {
                "match": {
                    "locL": [
                        {"name": "Les Costes - 409", "lid": "A=1@O=Les Costes@", "crd": {"x": 1517775, "y": 42541891}},
                        {"name": "SenseCrd", "lid": "L2"},
                    ]
                }
            }
        }
    ]
}


def test_to_hafas_and_coord():
    assert moute.to_hafas(42.5, 1.5) == {"x": 1500000, "y": 42500000}
    assert moute._coord(None) == (None, None)
    assert moute._coord({"x": None, "y": 1}) == (None, None)


def test_time_helpers():
    assert moute._hhmm("220500") == "22:05"
    assert moute._hhmm("01011300") == "01:13 +1d"
    assert moute._hhmm(None) is None
    assert moute._minutes(None) is None
    assert moute._minutes("220900") == 22 * 60 + 9


def test_live_buses():
    buses = moute.live_buses(client=FakeClient(payload=JGP))
    assert buses[0].line == "Bus L5" and buses[0].lat == 42.534268
    assert buses[0].to_dict()["direction"] == "Andorra la Vella"
    assert buses[1].lat is None  # no position


def test_station_board_delays_and_unknown_prod():
    deps = moute.station_board("LID", client=FakeClient(payload=SB))
    assert deps[0].delay_min == 4 and deps[0].realtime == "22:09"
    assert deps[1].delay_min is None and deps[1].realtime is None
    assert deps[2].line == "?" and deps[2].scheduled == "01:13 +1d"


def test_find_stops():
    stops = moute.find_stops("Costes", client=FakeClient(payload=LM))
    assert stops[0].lid.startswith("A=1") and stops[0].lat == 42.541891
    assert stops[1].lat is None


def test_result_errors():
    with pytest.raises(moute.MouteError):
        moute._result({"svcResL": []})
    with pytest.raises(moute.MouteError):
        moute._result({"svcResL": [{"err": "AUTH", "errTxt": "bad"}]})


def test_prod_name_non_int():
    assert moute._prod_name({"common": {"prodL": []}}, None) == "?"


def test_service_alerts():
    him = {"svcResL": [{"res": {"msgL": [{"head": "Tall L4", "text": "obres", "prio": 80}]}}]}
    assert moute.service_alerts(client=FakeClient(payload=him)) == [
        {"title": "Tall L4", "text": "obres", "priority": 80}
    ]
    empty = {"svcResL": [{"res": {"msgL": []}}]}
    assert moute.service_alerts(client=FakeClient(payload=empty)) == []


TS = {
    "svcResL": [
        {
            "res": {
                "common": {
                    "locL": [{"name": "La Massana"}, {"name": "Andorra la Vella"}],
                    "prodL": [{"name": "Bus L4"}],
                },
                "outConL": [
                    {
                        "dur": "013500",
                        "chg": 0,
                        "dep": {"locX": 0, "dTimeS": "081000"},
                        "arr": {"locX": 1, "aTimeS": "094500"},
                        "secL": [
                            {
                                "type": "JNY",
                                "dep": {"locX": 0, "dTimeS": "081000"},
                                "arr": {"locX": 1, "aTimeS": "094500"},
                                "jny": {"prodX": 0, "dirTxt": "Andorra la Vella"},
                            },
                            {"type": "WALK", "dep": {"locX": 1}, "arr": {"locX": 1}},
                        ],
                    }
                ],
            }
        }
    ]
}


def test_duration_and_loc_name():
    assert moute._duration("003500") == "35 min"
    assert moute._duration("013000") == "1h 30min"
    assert moute._duration(None) is None
    assert moute._loc_name({"common": {"locL": []}}, None) == "?"


def test_plan_trip():
    client = FakeClient(posts={"LocMatch": LM, "TripSearch": TS})
    trips = moute.plan_trip("La Massana", "Andorra la Vella", client=client)
    assert len(trips) == 1
    trip = trips[0]
    assert trip.duration == "1h 35min" and trip.departure == "08:10" and trip.arrival == "09:45"
    assert trip.changes == 0 and len(trip.legs) == 1  # WALK skipped
    assert trip.legs[0]["line"] == "Bus L4" and trip.legs[0]["origin"] == "La Massana"


def test_plan_trip_no_stops():
    empty = {"svcResL": [{"res": {"match": {"locL": []}}}]}
    assert moute.plan_trip("x", "y", client=FakeClient(posts={"LocMatch": empty})) == []


def test_decode_polyline():
    # Google's canonical example polyline.
    pts = moute._decode_polyline("_p~iF~ps|U_ulLnnqC_mqNvxq`@")
    assert len(pts) == 3
    assert round(pts[0][0], 3) == 38.5 and round(pts[0][1], 3) == -120.2


JGP2 = {"svcResL": [{"res": {"common": {"prodL": [{"name": "Bus L4"}]}, "jnyL": [{"prodX": 0, "jid": "JID-L4"}]}}]}

JD = {
    "svcResL": [
        {
            "res": {
                "common": {
                    "locL": [
                        {"name": "Parada A", "crd": {"x": 1478986, "y": 42578054}},
                        {"name": "Parada B", "crd": {"x": 1483733, "y": 42572823}},
                        {"name": "NoCrd"},
                    ],
                    "polyL": [{"crdEncYX": "_p~iF~ps|U_ulLnnqC_mqNvxq`@"}],
                },
                "journey": {
                    "dirTxt": "Andorra la Vella",
                    "polyG": {"polyXL": [0]},
                    "stopL": [{"locX": 0}, {"locX": 1}, {"locX": 2}, {"locX": 9}],
                },
            }
        }
    ]
}


def test_line_journey_id():
    assert moute.line_journey_id("L4", client=FakeClient(payload=JGP2)) == "JID-L4"
    assert moute.line_journey_id("L9", client=FakeClient(payload=JGP2)) is None


def test_line_journey_id_scheduled_fallback():
    no_live = {"svcResL": [{"res": {"common": {"prodL": []}, "jnyL": []}}]}
    hub = {"svcResL": [{"res": {"match": {"locL": [{"name": "Estació Nacional", "lid": "HUB", "crd": {"x": 1, "y": 1}}]}}}]}
    board = {"svcResL": [{"res": {"common": {"prodL": [{"name": "Bus L7"}]}, "jnyL": [{"prodX": 0, "jid": "JID-L7"}]}}]}
    client = FakeClient(posts={"JourneyGeoPos": no_live, "LocMatch": hub, "StationBoard": board})
    assert moute.line_journey_id("L7", client=client) == "JID-L7"


def test_match_jid_empty_needle():
    assert moute._match_jid({"jnyL": [{"prodX": 0}]}, "") is None


def test_journey_details():
    route = moute.journey_details("JID-L4", client=FakeClient(payload=JD))
    assert route.direction == "Andorra la Vella"
    assert [s["name"] for s in route.stops] == ["Parada A", "Parada B"]  # NoCrd + out-of-range skipped
    assert route.stops[0]["lat"] == 42.578054
    assert len(route.polyline) == 3
    assert route.to_dict()["direction"] == "Andorra la Vella"


def test_journey_details_polyline_edges():
    jd = {
        "svcResL": [
            {
                "res": {
                    "common": {
                        "locL": [],
                        "polyL": [{"crdEncYX": "_p~iF~ps|U_ulLnnqC_mqNvxq`@"}, {}],
                    },
                    "journey": {"dirTxt": "X", "polyG": {"polyXL": [0, 1, 5]}, "stopL": []},
                }
            }
        ]
    }
    route = moute.journey_details("J", client=FakeClient(payload=jd))
    # index 0 contributes 3 points; index 1 has no geometry; index 5 is out of range
    assert len(route.polyline) == 3 and route.stops == []
