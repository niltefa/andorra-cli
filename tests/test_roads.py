from __future__ import annotations

import pytest

from andorra_cli.packs import roads
from tests.conftest import FakeClient

CAMERAS = {
    "success": True,
    "result": [
        {"id": 42, "title": "CG2 Encamp Nord", "lat": "42.537", "lng": "1.589", "url_gif": "https://imgs.mobilitat.ad/a.gif", "category_id": 4},
        {"id": 7, "title": "CG1 Sant Julià", "lat": "bad", "lng": None, "url_gif": "", "category_id": 1},
    ],
}


def test_parse_cameras_and_floats():
    cams = roads.parse_cameras(CAMERAS)
    assert len(cams) == 2
    assert cams[0].lat == 42.537 and cams[0].gif_url.endswith("a.gif")
    assert cams[1].lat is None and cams[1].lon is None  # "bad"/None -> None
    assert cams[0].to_dict()["category"] == 4


def test_cameras_filter_and_limit():
    client = FakeClient(payload=CAMERAS)
    assert [c.id for c in roads.cameras(query="encamp", client=client)] == [42]
    assert len(roads.cameras(limit=1, client=client)) == 1


def test_result_unsuccessful_raises():
    with pytest.raises(roads.MobilitatError):
        roads.parse_cameras({"success": False})


def test_empty_result_is_tolerated():
    assert roads.parse_cameras({"success": True, "result": None}) == []


INCIDENTS = {
    "success": True,
    "result": [
        {
            "id": 992,
            "category": {"title": "Obres", "classification": "TARONJA"},
            "title": "Obres CG2 Canillo",
            "lat": 42.566,
            "lng": 1.599,
            "image": "https://imgs.mobilitat.ad/a.gif",
            "important": True,
        },
        {"id": 5, "title": "Sense categoria", "lat": "bad", "lng": None, "image": "", "important": False},
    ],
}


def test_parse_incidents():
    inc = roads.parse_incidents(INCIDENTS)
    assert len(inc) == 2
    assert inc[0].category == "Obres" and inc[0].severity == "TARONJA" and inc[0].lat == 42.566
    assert inc[0].important is True
    assert inc[1].category == "" and inc[1].lat is None and inc[1].important is False
    assert inc[0].to_dict()["image"].endswith("a.gif")


def test_incidents_via_client():
    inc = roads.incidents(client=FakeClient(payload=INCIDENTS))
    assert inc[0].title.startswith("Obres")


def test_snowplows_with_key_fallbacks():
    payload = {
        "success": True,
        "result": [
            {"lat": "42.5", "lng": "1.5", "heading": "90", "speed": "30"},
            {"latitude": "42.6", "longitude": "1.6"},
        ],
    }
    plows = roads.parse_snowplows(payload)
    assert plows[0].lat == 42.5 and plows[0].speed == 30.0
    assert plows[1].lat == 42.6 and plows[1].lon == 1.6  # latitude/longitude fallback
    assert plows[1].to_dict()["heading"] is None


def test_snowplows_and_snow_alert_via_client():
    assert roads.snowplows(client=FakeClient(payload={"success": True, "result": []})) == []
    assert roads.snow_alert(client=FakeClient(payload={"success": True, "result": True})) is True
    assert roads.snow_alert(client=FakeClient(payload={"success": True, "result": False})) is False


# ---------------------------------------------------- travel times (routes) ---
ROUTES = {
    "success": True,
    "result": [
        {"id": 5, "title_init": "Pas de la Casa", "title_final": "Km 0",
         "current_duration": 2000, "current_duration_traffic": 2580, "distance": 32000,
         "current_last_update": "2026-11-30T19:18:10"},   # ratio 1.29 -> dens
        {"id": 2, "title_init": "Canillo", "title_final": "Km 0",
         "current_duration": 600, "current_duration_traffic": 600, "distance": 9900},  # fluid
        {"id": 9, "title_init": "Arcalís", "title_final": "Km 0",
         "current_duration": 1000, "current_duration_traffic": 1500, "distance": "bad"},  # congestionat, km None
        {"id": 1, "title_init": "Encamp", "title_final": "Km 0"},  # no durations
    ],
}


def test_parse_routes_times_labels_and_sort():
    rs = roads.parse_routes(ROUTES)
    assert [r.origin for r in rs] == ["Arcalís", "Canillo", "Encamp", "Pas de la Casa"]
    by = {r.origin: r for r in rs}
    assert by["Pas de la Casa"].minuts == 43 and by["Pas de la Casa"].retard_min == 10
    assert by["Pas de la Casa"].transit == "dens" and by["Pas de la Casa"].distancia_km == 32.0
    assert by["Canillo"].transit == "fluid" and by["Canillo"].retard_min == 0
    assert by["Arcalís"].transit == "congestionat" and by["Arcalís"].distancia_km is None
    enc = by["Encamp"]
    assert enc.minuts is None and enc.minuts_lliure is None and enc.retard_min is None
    assert enc.transit == "" and enc.to_dict()["distancia_km"] is None


def test_transit_label_and_minuts_edges():
    assert roads._transit_label(100, 0) == ""       # free <= 0
    assert roads._transit_label("x", 100) == ""     # non-numeric traffic
    assert roads._transit_label(100, "x") == ""     # non-numeric free
    assert roads._minuts(None) is None
    assert roads._minuts(119) == 2


def test_travel_times_query_and_limit():
    client = FakeClient(payload=ROUTES)
    assert [r.origin for r in roads.travel_times(query="pas de la casa", client=client)] == ["Pas de la Casa"]
    assert len(roads.travel_times(query="km 0", client=client)) == 4  # matches destination
    assert len(roads.travel_times(limit=2, client=client)) == 2


# ------------------------------------------------------------- snow phases ---
NEVADES = {
    "success": True,
    "result": [
        {"nevades_color": {"name": "FASE NEGRA", "color": "#050608"}},
        {"nevades_color": {"name": "FASE NEGRA", "color": "#050608"}},
        {"nevades_color": {"name": "FASE GROGA", "color": "#f1c40f"}},
        {},  # missing nevades_color -> ("", "")
    ],
}


def test_parse_snow_phases_counts_and_sorts():
    ph = roads.parse_snow_phases(NEVADES)
    assert ph[0].fase == "FASE NEGRA" and ph[0].trams == 2 and ph[0].color == "#050608"
    names = [(p.fase, p.trams) for p in ph]
    assert ("FASE GROGA", 1) in names and ("", 1) in names


def test_snow_phases_via_client():
    assert roads.snow_phases(client=FakeClient(payload={"success": True, "result": []})) == []
    ph = roads.snow_phases(client=FakeClient(payload=NEVADES))
    assert ph[0].trams == 2 and ph[0].to_dict()["fase"] == "FASE NEGRA"


# -------------------------------------------------- points of interest ---
POINTS = {
    "success": True,
    "result": [
        {"id": 1, "category_id": 5, "title": "Carrer X AD500", "text": "<p>Punts de càrrega: 3</p>",
         "lat": "42.5", "lng": "1.5", "category": {"title": "Punts de càrrega vehicles elèctrics"}},
        {"id": 2, "category_id": 7, "title": "Aparcament Y", "text": "40 places",
         "lat": "bad", "lng": None, "category": {"title": "Aparcaments"}},
    ],
}


def test_parse_points_fields_and_floats():
    pts = roads.parse_points(POINTS)
    assert len(pts) == 2
    assert pts[0].category == "Punts de càrrega vehicles elèctrics" and pts[0].lat == 42.5
    assert pts[1].lat is None and pts[1].lon is None  # "bad"/None -> None
    assert pts[1].to_dict()["text"] == "40 places"


def test_points_category_filter():
    client = FakeClient(payload=POINTS)
    assert len(roads.points(client=client)) == 2
    ev = roads.points(category=5, client=client)
    assert [p.id for p in ev] == [1]
