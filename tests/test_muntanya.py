from __future__ import annotations

from andorra_cli.packs import muntanya
from tests.conftest import FakeClient

FEATS = {"features": [
    {"attributes": {"nom": " Refugi A ", "tipus": "Refugi guardat", "altitud": 2195,
                    "places": "6+4", "equipament": "Llar", "acces": "2h", "calendari": "Obert",
                    "gr": "GRP", "situacio": "La Massana", "telefon": " ", "foto": "http://x/a.jpg"},
     "geometry": {"points": [[1.47, 42.59]]}},
    {"attributes": {"nom": "Refugi B"}, "geometry": {"x": 1.6, "y": 42.5}},
    {"attributes": {"nom": "  "}, "geometry": {}},  # blank name -> dropped
    "bad",  # not a dict -> dropped
]}


def test_parse_sort_geometry_and_str():
    rs = muntanya.parse_refugis(FEATS["features"])
    assert [r.nom for r in rs] == ["Refugi A", "Refugi B"]  # sorted; nameless/bad dropped
    a = rs[0]
    assert a.altitud == 2195 and (a.lat, a.lon) == (42.59, 1.47)
    assert a.telefon == "" and a.tipus == "Refugi guardat"       # " " -> "", normal value kept
    assert a.to_dict()["foto"].endswith("a.jpg")
    b = rs[1]
    assert (b.lat, b.lon) == (42.5, 1.6) and b.tipus == ""       # x/y geom; missing attr -> ""


def test_lonlat_edges():
    assert muntanya._lonlat(None) == (None, None)
    assert muntanya._lonlat({}) == (None, None)


def test_refugis_fetches():
    rs = muntanya.refugis(client=FakeClient(payload=FEATS))
    assert rs[0].nom == "Refugi A"


GR_ROWS = {"features": [{"attributes": {"nom": "GR-11", "llargada_k": 72.0, "desnivell_": 3500,
                                        "dificultat": "Alta", "durada": "3 dies"}}]}


def test_camins_gr_success():
    out = muntanya.camins_gr(client=FakeClient(payload=GR_ROWS))
    assert len(out) == len(muntanya.GR_LAYERS)
    assert out[0]["nom"] == "GR-11" and out[0]["llargada_km"] == 72.0 and out[0]["dificultat"] == "Alta"


def test_camins_gr_empty_and_error():
    from andorra_cli.core import http

    out = muntanya.camins_gr(client=FakeClient(payload={"features": []}))
    assert out[0]["nom"] == muntanya.GR_LAYERS[0][1] and out[0]["llargada_km"] is None

    class Boom:
        def get_json(self, url, **k):
            raise http.HttpError("down")

    assert muntanya.camins_gr(client=Boom()) == []
