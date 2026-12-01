from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import patrimoni
from tests.conftest import FakeClient


def _feat(nom, tipus, classif, parr, estil, data, ring):
    return {
        "attributes": {"Codi": "C" + nom[:2], "Nom": nom, "Tipus_be": tipus,
                       "Classific": classif, "Parroquia": parr, "Estil": estil,
                       "Datacio": data, "Adreca": "x"},
        "geometry": {"rings": [ring]},
    }


# a tiny square ring -> centroid at its mean
_RING = [[1.50, 42.50], [1.52, 42.50], [1.52, 42.52], [1.50, 42.52], [1.50, 42.50]]

PAYLOAD = {
    "features": [
        _feat("Pont de la Margineda", "Pont", "Monument", "Andorra la Vella", "Arquitectura popular", "Segles XIV-XV", _RING),
        _feat("Església de Santa Coloma", "Església", "Monument", "Andorra la Vella", "Romànic", "Segles IX-XII", _RING),
        _feat("Casa Rull", "Casa pairal", " ", "Sant Julià de Lòria", "Popular", "Segle XVII", _RING),
        _feat("  ", "Pont", "Monument", "Canillo", "x", "y", _RING),  # no name -> dropped
    ]
}


def test_fold_clean_centroid_helpers():
    assert patrimoni._fold("Església") == "esglesia"
    assert patrimoni._clean("  ") is None and patrimoni._clean(3) is None
    lat, lon = patrimoni._centroid({"rings": [_RING]})
    assert round(lat, 2) == 42.51 and round(lon, 2) == 1.51
    assert patrimoni._centroid({}) == (None, None)
    assert patrimoni._centroid({"rings": [[]]}) == (None, None)


def test_build_query_wgs84():
    q = patrimoni.build_query(limit=50)
    assert "outSR=4326" in q and "resultRecordCount=50" in q and "Patrimoni_cultural" in q


def test_parse_bens_fields_drops_and_sorts():
    rows = patrimoni.parse_bens(PAYLOAD)
    assert [r["nom"] for r in rows] == ["Església de Santa Coloma", "Pont de la Margineda", "Casa Rull"]
    pont = next(r for r in rows if r["nom"].startswith("Pont"))
    assert pont["tipus"] == "Pont" and pont["classificacio"] == "Monument"
    assert pont["datacio"] == "Segles XIV-XV" and round(pont["lat"], 2) == 42.51
    casa = next(r for r in rows if r["nom"] == "Casa Rull")
    assert casa["classificacio"] is None  # blank classific -> None


def test_bens_filters_and_types():
    client = FakeClient(payload=PAYLOAD)
    out = tools.patrimoni_cultural(client=client)
    assert out["total"] == 3 and out["count"] == 3
    assert out["tipus_disponibles"] == ["Casa pairal", "Església", "Pont"]
    assert patrimoni.bens(tipus="esglesia", client=FakeClient(payload=PAYLOAD))["total"] == 1
    assert patrimoni.bens(parroquia="sant julia", client=FakeClient(payload=PAYLOAD))["total"] == 1
    assert patrimoni.bens(classificacio="monument", client=FakeClient(payload=PAYLOAD))["total"] == 2
    assert patrimoni.bens(query="margineda", client=FakeClient(payload=PAYLOAD))["total"] == 1
    assert patrimoni.bens(limit=1, client=FakeClient(payload=PAYLOAD))["count"] == 1
