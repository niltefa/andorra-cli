from __future__ import annotations

from andorra_cli.packs import estadistica as est
from tests.conftest import FakeClient

CATALOG = {
    "total": 2,
    "results": [
        {
            "title": " Població 2010-2025 ",
            "type": "Feature Service",
            "id": "abc123",
            "url": "https://sig.govern.ad/server/rest/services/Hosted/Poblacio/FeatureServer",
            "snippet": " sèrie de població ",
        },
        "not-a-dict",  # skipped
    ],
}

RECORDS = {
    "features": [
        {"attributes": {"NomIPE": "Repsol Encamp", "NOM": "Encamp", "CARRER": "CG2",
                        "Titular": "BECSOL", "DESCRIPCIO": "Gasoil<br>Gasolina 95<br>"},
         "geometry": {"rings": [[[1.0, 42.0], [1.2, 42.0], [1.2, 42.2], [1.0, 42.2]]]}},
        {"attributes": {"NOM": "La Massana", "CARRER": "CG3", "Titular": "X", "DESCRIPCIO": ""},
         "geometry": {"x": 1.5, "y": 42.5}},
        "bad",  # skipped
    ]
}


def test_dataset_and_parse_catalog():
    sets = est.parse_catalog(CATALOG)
    assert len(sets) == 1
    d = sets[0]
    assert d.title == "Població 2010-2025" and d.type == "Feature Service"
    assert d.item_id == "abc123" and d.service_url.endswith("FeatureServer")
    assert d.snippet == "sèrie de població"
    assert d.to_dict()["title"] == "Població 2010-2025"
    # payload with no results / not a dict → empty
    assert est.parse_catalog({"total": 0}) == []
    assert est.parse_catalog("nope") == []


def test_search_with_and_without_query():
    client = FakeClient(payload=CATALOG)
    est.search("carburant", client=client, size=5)
    url = client.urls[-1]
    assert "orgid%3A" + est.ORG_ID in url and "carburant" in url and "num=5" in url
    # blank query → only the org filter, no trailing term
    client2 = FakeClient(payload=CATALOG)
    est.search("   ", client=client2)
    assert "carburant" not in client2.urls[-1] and "orgid%3A" + est.ORG_ID in client2.urls[-1]


def test_parse_records():
    rows = est.parse_records(RECORDS)
    assert len(rows) == 2 and rows[0]["NOM"] == "Encamp"
    assert est.parse_records({}) == []
    assert est.parse_records("x") == []


def test_records_builds_query_url():
    client = FakeClient(payload=RECORDS)
    out = est.records("https://sig.govern.ad/server/rest/services/X/FeatureServer/0/",
                      client=client, where="NOM='Encamp'", out_fields="NOM", limit=10)
    assert len(out) == 2
    url = client.urls[-1]
    assert url.startswith("https://sig.govern.ad/server/rest/services/X/FeatureServer/0/query?")
    assert "resultRecordCount=10" in url and "returnGeometry=false" in url and "outFields=NOM" in url


def test_fuel_stations():
    stations = est.fuel_stations(client=FakeClient(payload=RECORDS))
    assert stations[0]["nom"] == "Repsol Encamp"  # NomIPE wins
    assert stations[0]["productes"] == ["Gasoil", "Gasolina 95"]  # <br> split, blanks dropped
    assert stations[1]["nom"] == "La Massana"  # falls back to NOM
    assert stations[1]["productes"] == []
    assert stations[0]["lat"] == 42.1 and stations[0]["lon"] == 1.1   # polygon centroid
    assert (stations[1]["lat"], stations[1]["lon"]) == (42.5, 1.5)    # point x/y
    assert est.fuel_stations(client=FakeClient(payload={"features": []})) == []


def test_centroid_shapes():
    assert est._centroid({"points": [[1.4, 42.6]]}) == (42.6, 1.4)
    assert est._centroid(None) == (None, None)
    assert est._centroid({"rings": [[]]}) == (None, None)  # empty ring -> no x/y -> None


def test_features_keeps_geometry():
    payload = {"features": [
        {"attributes": {"nom": "x"}, "geometry": {"points": [[1.5, 42.5]]}},
        "bad",  # skipped
    ]}
    client = FakeClient(payload=payload)
    feats = est.features("https://sig.govern.ad/x/FeatureServer/0/", client=client, limit=5)
    assert len(feats) == 1 and feats[0]["geometry"]["points"][0] == [1.5, 42.5]
    url = client.urls[-1]
    assert "returnGeometry=true" in url and "outSR=4326" in url and "resultRecordCount=5" in url
    assert est.features("u", client=FakeClient(payload={})) == []     # dict, no features
    assert est.features("u", client=FakeClient(payload=[])) == []      # not a dict
