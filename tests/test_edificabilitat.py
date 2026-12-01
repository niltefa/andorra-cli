from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import edificabilitat as ed
from tests.conftest import FakeClient

IDENT = {
    "results": [
        {"layerName": "Edificabilitat - Sant Julià",
         "attributes": {"codi": "A", "Risc": "Corrents d'Arrossegalls",
                        "Estudi": "https://sig.govern.ad/estudis/ca_sant_julia.pdf",
                        "Llegenda": "https://sig.govern.ad/llegendes/sj.bmp"}},
        {"layerName": "Actuacions - Sant Julià",
         "attributes": {"Layer": "x", "ID1": 29}},  # no codi -> dropped
        {"layerName": "Edificabilitat - Sant Julià",
         "attributes": {"codi": "  ", "Risc": "x"}},  # blank codi -> dropped
    ]
}


def test_zona_and_clean():
    assert ed._zona("Edificabilitat - Sant Julià") == "Sant Julià"
    assert ed._zona("cortals d'Encamp") == "cortals d'Encamp"  # no separator -> whole
    assert ed._zona(None) is None
    assert ed._clean("  ") is None and ed._clean(5) is None


def test_identify_url():
    u = ed.identify_url(42.46, 1.49)
    assert "/identify?" in u and "esriGeometryPoint" in u and "sr=4326" in u
    assert "layers=all" in u and "tolerance=3" in u


def test_parse_parcelles_keeps_only_coded():
    rows = ed.parse_parcelles(IDENT)
    assert len(rows) == 1  # only the one with a real codi
    p = rows[0]
    assert p["zona"] == "Sant Julià" and p["codi"] == "A"
    assert p["risc"] == "Corrents d'Arrossegalls" and p["estudi"].endswith(".pdf")


def test_parcella_tool_with_data():
    out = tools.parcella_edificabilitat(42.4637, 1.4914, client=FakeClient(payload=IDENT))
    assert out["count"] == 1 and out["parcelles"][0]["codi"] == "A"
    assert out["lat"] == 42.4637 and "codi oficial" in out["nota"]


def test_parcella_no_coverage():
    out = ed.parcella(42.60, 1.60, client=FakeClient(payload={"results": []}))
    assert out["count"] == 0 and out["parcelles"] == []
    assert "No hi ha dades" in out["nota"]
