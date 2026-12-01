from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import espais
from tests.conftest import FakeClient

META = {"layers": [
    {"id": 3, "name": "Parc Natural de la Vall de Sorteny"},
    {"id": 5, "name": "Parc Natural del Comapedrosa"},
]}
FEAT = {"features": [{"attributes": {"DESCRIP": "PARC X", "AREA": 10676572.6,
                                     "OBSERVACIO": "BOPA 35, any 11"}}]}
IDENT = {"results": [
    {"layerName": "Parc Natural del Comapedrosa", "attributes": {}},
    {"layerName": "Parc Natural del Comapedrosa", "attributes": {}},  # dup -> collapsed
    {"layerName": "  ", "attributes": {}},  # blank -> skipped
]}


def _list_client():
    return FakeClient(jsons={"MapServer?f=json": META, "/query": FEAT})


def test_clean_and_area_helpers():
    assert espais._clean("  ") is None and espais._clean(3) is None
    assert espais._area_km2({"AREA": 2_000_000}) == 2.0
    assert espais._area_km2({"SDE.X.Area": 15_400_000}) == 15.4
    assert espais._area_km2({"x": 5}) is None and espais._area_km2({"Area": 0}) is None


def test_parse_espai_name_fallback():
    a = espais.parse_espai("Parc X", {"NOMEIN": "Nom oficial", "OBSERVACIO": "BOPA 1"})
    assert a["nom"] == "Parc X" and a["descripcio"] == "Nom oficial" and a["referencia"] == "BOPA 1"


def test_parse_al_punt_distinct():
    assert espais.parse_al_punt(IDENT) == ["Parc Natural del Comapedrosa"]


def test_urls():
    assert espais.metadata_url().endswith("MapServer?f=json")
    assert "/5/query" in espais.layer_query_url(5)
    u = espais.identify_url(42.59, 1.46)
    assert "/identify?" in u and "layers=all" in u and "sr=4326" in u


def test_llista_via_client():
    out = tools.espais_protegits(client=_list_client())  # no coords -> list
    assert out["count"] == 2
    # sorted by name: "…de la Vall de Sorteny" sorts before "…del Comapedrosa"
    assert out["espais"][0]["nom"] == "Parc Natural de la Vall de Sorteny"
    sorteny = out["espais"][0]
    assert sorteny["area_km2"] == 10.7 and sorteny["referencia"] == "BOPA 35, any 11"


def test_al_punt_via_client():
    inside = tools.espais_protegits(42.591, 1.459, client=FakeClient(payload=IDENT))
    assert inside["dins"] is True and inside["espais"] == ["Parc Natural del Comapedrosa"]
    outside = espais.espais_protegits(42.50, 1.52, client=FakeClient(payload={"results": []}))
    assert outside["dins"] is False and "no és dins" in outside["nota"]
