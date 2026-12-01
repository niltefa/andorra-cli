from __future__ import annotations

import pytest

from andorra_cli.core import http
from andorra_cli.packs import residus
from tests.conftest import FakeClient


class SeqClient:
    def __init__(self, results):
        self.results = list(results); self.calls = 0
    def get_json(self, url, **kwargs):
        r = self.results[self.calls]; self.calls += 1
        if isinstance(r, Exception): raise r
        return r


PAYLOAD = {
    "elements": [
        {"lat": 42.50, "lon": 1.52, "tags": {
            "name": "Deixalleria Comunal", "recycling_type": "centre"}},
        {"center": {"lat": 42.51, "lon": 1.53}, "tags": {
            "recycling_type": "container", "recycling:glass": "yes",
            "recycling:paper": "yes", "recycling:unobtanium": "yes", "recycling:cans": "no",
            "addr:city": "Encamp"}},
        {"tags": {"amenity": "recycling"}},  # no coords → skipped
    ]
}


def test_build_query():
    q = residus.build_query(limit=50)
    assert 'nwr["amenity"="recycling"]' in q and "42.42" in q and "out tags center 50;" in q


def test_materials_labels_only_yes_and_known():
    mats = residus._materials({
        "recycling:glass": "yes", "recycling:paper": "yes",
        "recycling:unobtanium": "yes", "recycling:cans": "no"})
    assert mats == ["Vidre", "Paper"]


def test_parse_sorts_deixalleria_first_and_skips_coordless():
    rows = residus.parse(PAYLOAD)
    assert len(rows) == 2  # coordless dropped
    assert rows[0]["tipus"] == "Deixalleria" and rows[0]["nom"] == "Deixalleria Comunal"
    cont = rows[1]
    assert cont["tipus"] == "Contenidors" and cont["nom"] == "Punt de reciclatge"
    assert cont["materials"] == ["Vidre", "Paper"] and cont["parroquia"] == "Encamp"
    assert (cont["lat"], cont["lon"]) == (42.51, 1.53)


def test_punts_fallback_and_fail_and_no_endpoints():
    rows = residus.punts_reciclatge(client=SeqClient([http.HttpError("x"), PAYLOAD]), endpoints=("a", "b"))
    assert rows[0]["tipus"] == "Deixalleria"
    with pytest.raises(http.HttpError):
        residus.punts_reciclatge(client=SeqClient([http.HttpError("a"), http.HttpError("b")]), endpoints=("a", "b"))
    with pytest.raises(http.HttpError):
        residus.punts_reciclatge(client=FakeClient(payload=PAYLOAD), endpoints=())


def test_recursos():
    r = residus.recursos()
    assert any("sostenibilitat" in x["url"] for x in r)
