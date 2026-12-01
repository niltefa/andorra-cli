from __future__ import annotations

import pytest

from andorra_cli import tools
from andorra_cli.core import http
from andorra_cli.packs import aparcaments, roads
from tests.conftest import FakeClient

PAYLOAD = {
    "elements": [
        # named area (uses center), surface, capacity 500, Encamp, fee, operator
        {"type": "way", "center": {"lat": 42.5, "lon": 1.5},
         "tags": {"name": "P1", "amenity": "parking", "parking": "surface",
                  "capacity": "500", "addr:city": "Encamp", "fee": "yes",
                  "operator": "Comú"}},
        # unnamed node, underground, non-numeric capacity -> None
        {"type": "node", "lat": 42.51, "lon": 1.52,
         "tags": {"amenity": "parking", "parking": "underground", "capacity": "abc"}},
        # private -> dropped
        {"type": "node", "lat": 42.52, "lon": 1.53,
         "tags": {"amenity": "parking", "access": "private"}},
        # no coordinates -> dropped
        {"type": "way", "tags": {"name": "NoCoords", "amenity": "parking"}},
        # named node, unknown parking type, no capacity tag
        {"type": "node", "lat": 42.53, "lon": 1.54,
         "tags": {"name": "P2", "amenity": "parking", "parking": "foo"}},
    ]
}


# ---------------------------------------------------------------- build_query ---
def test_build_query_targets_parking_in_andorra():
    q = aparcaments.build_query(limit=30)
    assert '"amenity"="parking"' in q and "out tags center 30" in q


# ----------------------------------------------------------------- _capacitat ---
def test_capacitat_variants():
    assert aparcaments._capacitat({}) is None
    assert aparcaments._capacitat({"capacity": "500"}) == 500
    assert aparcaments._capacitat({"capacity": "abc"}) is None


# -------------------------------------------------------------- parse_parkings ---
def test_parse_drops_private_and_coordless():
    rows = aparcaments.parse_parkings(PAYLOAD)
    assert [r["nom"] for r in rows] == ["P1", "P2", "Aparcament públic"]


def test_parse_named_row_fields():
    first = aparcaments.parse_parkings(PAYLOAD)[0]
    assert first == {
        "nom": "P1", "anonim": False, "tipus": "a l'aire lliure",
        "parroquia": "Encamp", "capacitat": 500, "fee": "yes", "acces": None,
        "operador": "Comú", "lat": 42.5, "lon": 1.5,
    }


def test_parse_unnamed_and_unknown_type():
    rows = aparcaments.parse_parkings(PAYLOAD)
    unnamed = rows[2]
    assert unnamed["anonim"] is True and unnamed["tipus"] == "subterrani"
    assert unnamed["capacitat"] is None
    assert rows[1]["tipus"] == "foo"  # unknown parking tag passes through


# ---------------------------------------------------------------- aparcaments ---
def test_aparcaments_live_shape():
    out = aparcaments.aparcaments(limit=10, client=FakeClient(payload=PAYLOAD))
    assert out["count"] == 3
    assert len(out["temps_real"]) == len(aparcaments.TEMPS_REAL) == 7
    assert "OpenStreetMap" in out["font"]


def test_aparcaments_query_filter():
    out = aparcaments.aparcaments(query="p1", client=FakeClient(payload=PAYLOAD))
    assert out["count"] == 1 and out["aparcaments"][0]["nom"] == "P1"


def test_aparcaments_parroquia_filters_parkings_and_scopes_links():
    # No car park is tagged Andorra la Vella here, but its live-counter link is.
    out = aparcaments.aparcaments(parroquia="andorra la vella", client=FakeClient(payload=PAYLOAD))
    assert out["count"] == 0
    assert [t["parroquia"] for t in out["temps_real"]] == ["Andorra la Vella"]


def test_aparcaments_parroquia_with_link_scopes_to_that_parish():
    out = aparcaments.aparcaments(parroquia="encamp", client=FakeClient(payload=PAYLOAD))
    assert out["count"] == 1  # P1 is in Encamp
    assert [t["parroquia"] for t in out["temps_real"]] == ["Encamp"]


def test_aparcaments_unknown_parroquia_falls_back_to_all():
    # A parish name matching no official link -> every link is shown.
    out = aparcaments.aparcaments(parroquia="xyz-no-such", client=FakeClient(payload=PAYLOAD))
    assert out["count"] == 0
    assert len(out["temps_real"]) == 7


def test_aparcaments_limit():
    out = aparcaments.aparcaments(limit=1, client=FakeClient(payload=PAYLOAD))
    assert out["count"] == 1


def test_aparcaments_all_endpoints_fail_raises():
    client = FakeClient(jsons={"interpreter": "__raise__"})
    with pytest.raises(http.HttpError):
        aparcaments.aparcaments(client=client)


def test_aparcaments_no_endpoints_raises_fallback():
    with pytest.raises(http.HttpError):
        aparcaments.aparcaments(endpoints=(), client=FakeClient(payload=PAYLOAD))


# ----------------------------------------------------------- tools wrapper ---
def test_tool_aparcaments():
    out = tools.aparcaments(client=FakeClient(payload=PAYLOAD))
    assert out["count"] == 3 and "temps_real" in out


def test_tool_aparcaments_with_query():
    out = tools.aparcaments(query="p2", limit=5, client=FakeClient(payload=PAYLOAD))
    assert out["count"] == 1 and out["aparcaments"][0]["nom"] == "P2"


# ===================== live occupancy + trend ==============================
def _occ(nom, total, free):
    return {"attributes": {"NOM": nom, "PARROQUIA": "Andorra la Vella",
                           "PREU_HORA": 2.4, "TOTALOCCUPANCY": total,
                           "FREEOCCUPANCY": free, "COORDX": 1.5, "COORDY": 42.5}}


OCC_PAYLOAD = {"features": [
    _occ("Alfa", 100, 80),      # molt lliure (80%)
    _occ("Bravo", 100, 30),     # ple a mitges (<=35)
    _occ("Charlie", 100, 5),    # gairebé ple (<=10)
    _occ("Delta", 100, 0),      # complet
    _occ("Echo", 100, 50),      # disponible (<=60)
    _occ("India", 100, 120),    # clamped to 100 -> molt lliure
    _occ("Foxtrot", 0, 0),      # total 0 -> dropped
    {"attributes": {"NOM": "Golf", "TOTALOCCUPANCY": None, "FREEOCCUPANCY": 5}},  # dropped
    {"attributes": {"NOM": "Hotel", "TOTALOCCUPANCY": 50, "FREEOCCUPANCY": None}},  # dropped
]}


def test_parse_ocupacio_keeps_counters_and_orders():
    rows = aparcaments.parse_ocupacio(OCC_PAYLOAD)
    assert [r["nom"] for r in rows] == ["India", "Alfa", "Echo", "Bravo", "Charlie", "Delta"]
    assert [r["estat"] for r in rows] == [
        "molt lliure", "molt lliure", "disponible", "ple a mitges", "gairebé ple", "complet"
    ]


def test_parse_ocupacio_clamps_free_to_total():
    india = aparcaments.parse_ocupacio(OCC_PAYLOAD)[0]
    assert india["nom"] == "India" and india["lliures"] == 100 and india["percentatge_lliure"] == 100


def test_trend_label_bands():
    assert aparcaments._trend_label(5) == "s'està buidant"
    assert aparcaments._trend_label(-5) == "s'està omplint"
    assert aparcaments._trend_label(1) == "estable"


def test_history_path_resolution(monkeypatch):
    monkeypatch.delenv("ANDORRA_PARKING_HISTORY", raising=False)
    monkeypatch.delenv("ANDORRA_CLI_DATA", raising=False)
    assert aparcaments._history_path("/x/h.json") == "/x/h.json"
    assert aparcaments._history_path(None) is None
    monkeypatch.setenv("ANDORRA_CLI_DATA", "/data")
    assert aparcaments._history_path(None).endswith("/data/parking_history.json")
    monkeypatch.setenv("ANDORRA_PARKING_HISTORY", "/explicit.json")
    assert aparcaments._history_path(None) == "/explicit.json"


def test_read_history_variants(tmp_path):
    missing = tmp_path / "nope.json"
    assert aparcaments._read_history(str(missing)) == {}
    bad = tmp_path / "bad.json"
    bad.write_text("not json", encoding="utf-8")
    assert aparcaments._read_history(str(bad)) == {}
    nondict = tmp_path / "list.json"
    nondict.write_text("[1, 2]", encoding="utf-8")
    assert aparcaments._read_history(str(nondict)) == {}
    good = tmp_path / "ok.json"
    good.write_text('{"ts": 1, "lliures": {"Alfa": 7}}', encoding="utf-8")
    assert aparcaments._read_history(str(good))["lliures"] == {"Alfa": 7}


def test_write_history_roundtrip_and_unwritable(tmp_path):
    path = tmp_path / "sub" / "h.json"
    aparcaments._write_history(str(path), {"Alfa": 7}, 1.0)
    assert aparcaments._read_history(str(path))["lliures"] == {"Alfa": 7}
    # a file where a directory is expected -> makedirs raises -> swallowed
    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")
    aparcaments._write_history(str(blocker / "deep" / "h.json"), {"A": 1}, 1.0)  # no raise


def test_ocupacio_snapshot_without_history(monkeypatch):
    monkeypatch.delenv("ANDORRA_PARKING_HISTORY", raising=False)
    monkeypatch.delenv("ANDORRA_CLI_DATA", raising=False)
    out = aparcaments.ocupacio(client=FakeClient(payload=OCC_PAYLOAD))
    assert out["count"] == 6
    assert out["total_places"] == 600 and out["total_lliures"] == 265
    assert out["percentatge_lliure"] == 44
    assert out["tendencia_disponible"] is False


def test_ocupacio_with_history_computes_trend(tmp_path):
    path = str(tmp_path / "h.json")
    aparcaments._write_history(path, {"Alfa": 70, "India": 100}, 1.0)
    out = aparcaments.ocupacio(
        history_path=path, client=FakeClient(payload=OCC_PAYLOAD), now=2.0
    )
    assert out["tendencia_disponible"] is True
    by = {r["nom"]: r for r in out["aparcaments"]}
    assert by["Alfa"]["variacio_llocs"] == 10 and by["Alfa"]["tendencia"] == "s'està buidant"
    assert by["India"]["tendencia"] == "estable"  # delta 0
    assert "tendencia" not in by["Charlie"]  # not in previous reading
    # current reading was persisted
    assert aparcaments._read_history(path)["lliures"]["Alfa"] == 80


def test_ocupacio_parroquia_filter_empty_gives_none_percent():
    out = aparcaments.ocupacio(parroquia="encamp", client=FakeClient(payload=OCC_PAYLOAD))
    assert out["count"] == 0 and out["percentatge_lliure"] is None


def test_tool_ocupacio_aparcaments(monkeypatch):
    monkeypatch.delenv("ANDORRA_PARKING_HISTORY", raising=False)
    monkeypatch.delenv("ANDORRA_CLI_DATA", raising=False)
    out = tools.ocupacio_aparcaments(client=FakeClient(payload=OCC_PAYLOAD))
    assert out["count"] == 6 and "total_lliures" in out


# ===================== official national car parks (points cat 7) ==========
PARK_POINTS = {
    "success": True,
    "result": [
        {"id": 47, "category_id": 7, "title": "Aparcament Comunal Centre Històric",
         "text": "180 places", "lat": "42.46", "lng": "1.49", "category": {"title": "Aparcaments"}},
        {"id": 48, "category_id": 7, "title": "Aparcament Comunal la Valireta",
         "text": "5 places", "lat": "42.47", "lng": "1.5", "category": {"title": "Aparcaments"}},
        {"id": 49, "category_id": 7, "title": "Aparcament sense capacitat",
         "text": "", "lat": None, "lng": None, "category": {"title": "Aparcaments"}},
    ],
}


def test_places_parsing():
    assert aparcaments._places("180 places") == 180
    assert aparcaments._places("") is None
    assert aparcaments._places("sense xifra") is None


def test_parse_oficials_sorts_by_capacity():
    rows = aparcaments.parse_oficials(roads.parse_points(PARK_POINTS))
    assert [r["places"] for r in rows] == [180, 5, None]  # largest first, None last
    assert rows[0]["nom"].endswith("Centre Històric")


def test_oficials_totals_and_filter():
    client = FakeClient(payload=PARK_POINTS)
    out = aparcaments.oficials(client=client)
    assert out["count"] == 3 and out["total_places"] == 185
    assert aparcaments.oficials(query="valireta", client=client)["count"] == 1
    assert aparcaments.oficials(limit=1, client=client)["count"] == 1


def test_tool_aparcaments_oficials():
    out = tools.aparcaments_oficials(client=FakeClient(payload=PARK_POINTS))
    assert out["count"] == 3 and out["total_places"] == 185
