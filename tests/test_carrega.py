from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import carrega, roads
from tests.conftest import FakeClient

POINTS = {
    "success": True,
    "result": [
        {"id": 1, "category_id": 5, "title": "Carrer Prada Casadet, AD500 Andorra la Vella, Andorra",
         "text": "<p>Punts de càrrega: 3</p>  ", "lat": "42.506", "lng": "1.522",
         "category": {"title": "Punts de càrrega vehicles elèctrics"}},
        {"id": 2, "category_id": 5, "title": "Avinguda Consell General, AD200 Encamp, Andorra",
         "text": "<p>Punts de càrrega: 2</p>", "lat": "42.53", "lng": "1.58",
         "category": {"title": "Punts de càrrega vehicles elèctrics"}},
        {"id": 3, "category_id": 5, "title": "Avinguda Rocafort, AD600 Sant Julià de Lòria",
         "text": "<p>Punts de càrrega: 1</p>", "lat": "42.46", "lng": "1.49",
         "category": {"title": "Punts de càrrega vehicles elèctrics"}},
        {"id": 4, "category_id": 5, "title": "Pàrquing intern sense codi",
         "text": "sense dades", "lat": None, "lng": None,
         "category": {"title": "Punts de càrrega vehicles elèctrics"}},
        {"id": 9, "category_id": 7, "title": "Aparcament X", "text": "40 places",
         "category": {"title": "Aparcaments"}},  # other category -> ignored by points(category=5)
    ],
}


def test_sockets_and_parroquia_helpers():
    assert carrega._sockets("<p>Punts de càrrega: 3</p>") == 3
    assert carrega._sockets("sense numero") is None
    assert carrega._parroquia("x AD500 y") == "Andorra la Vella"
    assert carrega._parroquia("AD600 Sant Julià") == "Sant Julià de Lòria"
    assert carrega._parroquia("sense codi postal") is None


def test_parse_punts_sorts_and_fields():
    ev = [p for p in roads.parse_points(POINTS) if p.category_id == 5]
    rows = carrega.parse_punts(ev)
    assert [r["endolls"] for r in rows] == [3, 2, 1, None]  # most sockets first, None last
    assert rows[0]["parroquia"] == "Andorra la Vella" and rows[0]["lat"] == 42.506
    assert rows[-1]["parroquia"] is None and rows[-1]["lat"] is None


def test_punts_carrega_totals_and_filters():
    client = FakeClient(payload=POINTS)
    out = carrega.punts_carrega(client=client)
    assert out["count"] == 4 and out["total_endolls"] == 6
    assert out["punts"][0]["adreca"].startswith("Carrer Prada")
    assert carrega.punts_carrega(parroquia="encamp", client=client)["count"] == 1
    assert carrega.punts_carrega(query="rocafort", client=client)["count"] == 1
    assert carrega.punts_carrega(limit=2, client=client)["count"] == 2


def test_tool_punts_carrega():
    out = tools.punts_carrega(client=FakeClient(payload=POINTS))
    assert out["count"] == 4 and "total_endolls" in out
