from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import turisme
from tests.conftest import FakeClient


def _feat(nom, cat, parr, alt, lat, lon, nom_ca="Església", web=" ", adr="x"):
    return {
        "attributes": {"nom": nom, "nom_ca": nom_ca, "categoria": cat, "adr_geocod": adr,
                       "altitud": alt, "web": web, "parroquia_": parr, "cat_poi": 11},
        "geometry": {"x": lon, "y": lat},
    }


PAYLOAD = {
    "features": [
        _feat("Sant Serni de Llorts", "Església oratori", 3, 0, 42.60, 1.52),
        _feat("Refugi de Montmalús", "Refugis muntanya", 2, 2445, 42.50, 1.68, nom_ca="Refugi"),
        _feat("Càmping Casal", "Càmpings", 1, 0, 42.57, 1.60, nom_ca="Càmping", web="http://c.ad"),
        _feat("", "Buit", 1, 0, 42.5, 1.5),              # no name -> dropped
        {"attributes": {"nom": "Sense coords", "categoria": "X", "parroquia_": 9,
                        "altitud": 10}, "geometry": {}},  # no coords -> dropped
    ]
}


def test_fold_and_clean_helpers():
    assert turisme._fold("Església Oratori") == "esglesia oratori"
    assert turisme._clean("  ") is None and turisme._clean(5) is None
    assert turisme._clean(" Refugi ") == "Refugi"


def test_build_query_wgs84():
    q = turisme.build_query(limit=50)
    assert "outSR=4326" in q and "resultRecordCount=50" in q


def test_parse_pois_fields_drops_and_sorts():
    rows = turisme.parse_pois(PAYLOAD)
    assert [r["nom"] for r in rows] == ["Càmping Casal", "Sant Serni de Llorts", "Refugi de Montmalús"]
    refugi = next(r for r in rows if r["nom"].startswith("Refugi"))
    assert refugi["categoria"] == "Refugis muntanya" and refugi["parroquia"] == "Encamp"
    assert refugi["altitud_m"] == 2445 and refugi["lat"] == 42.50
    camping = rows[0]
    assert camping["web"] == "http://c.ad" and camping["altitud_m"] is None  # altitud 0 -> None
    assert camping["parroquia"] == "Canillo"


def test_pois_filters_and_categories():
    client = FakeClient(payload=PAYLOAD)
    full = tools.turisme(client=client)
    assert full["total"] == 3 and full["count"] == 3
    assert full["categories"] == ["Càmpings", "Església oratori", "Refugis muntanya"]
    # accent-insensitive category filter
    assert turisme.pois(categoria="esglesia", client=FakeClient(payload=PAYLOAD))["total"] == 1
    assert turisme.pois(parroquia="encamp", client=FakeClient(payload=PAYLOAD))["total"] == 1
    assert turisme.pois(query="montmalus", client=FakeClient(payload=PAYLOAD))["total"] == 1
    assert turisme.pois(limit=1, client=FakeClient(payload=PAYLOAD))["count"] == 1
