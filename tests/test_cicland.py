from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import cicland, roads
from tests.conftest import FakeClient

POINTS = {
    "success": True,
    "result": [
        {"id": 1, "category_id": 8, "title": "Govern (Prada Casadet)", "text": "10 punts",
         "lat": "42.506", "lng": "1.522", "category": {"title": "Cicland"}},
        {"id": 2, "category_id": 8, "title": "Plaça Carlemany", "text": "6 punts",
         "lat": "42.566", "lng": "1.60", "category": {"title": "Cicland"}},
        {"id": 3, "category_id": 8, "title": "Punt sense xifra", "text": "",
         "lat": None, "lng": None, "category": {"title": "Cicland"}},
        {"id": 9, "category_id": 5, "title": "Carregador", "text": "<p>Punts de càrrega: 2</p>",
         "category": {"title": "Punts de càrrega vehicles elèctrics"}},  # other category -> ignored
    ],
}


def test_punts_helper():
    assert cicland._punts("6 punts") == 6
    assert cicland._punts("") is None
    assert cicland._punts("sense xifra") is None


def test_parse_estacions_sorts_and_fields():
    bikes = [p for p in roads.parse_points(POINTS) if p.category_id == 8]
    rows = cicland.parse_estacions(bikes)
    assert [r["punts"] for r in rows] == [10, 6, None]  # most points first, None last
    assert rows[0]["lloc"].startswith("Govern") and rows[0]["lat"] == 42.506
    assert rows[-1]["lat"] is None


def test_estacions_totals_and_filters():
    client = FakeClient(payload=POINTS)
    out = cicland.estacions(client=client)
    assert out["count"] == 3 and out["total_punts"] == 16
    assert cicland.estacions(query="carlemany", client=client)["count"] == 1
    assert cicland.estacions(limit=1, client=client)["count"] == 1


def test_tool_cicland():
    out = tools.cicland(client=FakeClient(payload=POINTS))
    assert out["count"] == 3 and out["total_punts"] == 16
