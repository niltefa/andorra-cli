from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import estanys
from tests.conftest import FakeClient

# small square rings -> centroid at their mean
_R1 = [[1.48, 42.64], [1.50, 42.64], [1.50, 42.66], [1.48, 42.66], [1.48, 42.64]]
_R2 = [[1.52, 42.60], [1.54, 42.60], [1.54, 42.62], [1.52, 42.62], [1.52, 42.60]]


def _lake(nom, altitud, area, ring):
    return {"attributes": {"estany": nom, "altitud": altitud, "area": area},
            "geometry": {"rings": [ring]}}


PAYLOAD = {
    "features": [
        _lake("Estany de Creussans", 2442, 12000, _R1),
        _lake("Estany Mort", 2507, 8000, _R2),
        _lake("  ", 2300, 600, _R1),              # unnamed -> anonim
        _lake("Estany sense geo", 2400, 500, []),  # no centroid -> dropped
    ]
}


def test_helpers():
    assert estanys._fold("Estany Mort") == "estany mort"
    assert estanys._clean("  ") is None and estanys._clean(5) is None
    assert estanys._num(2442) == 2442 and estanys._num(0) is None and estanys._num("x") is None
    lat, lon = estanys._centroid({"rings": [_R2]})
    assert round(lat, 2) == 42.61 and round(lon, 2) == 1.53
    assert estanys._centroid({}) == (None, None)


def test_build_query_wgs84():
    q = estanys.build_query(limit=99)
    assert "outSR=4326" in q and "resultRecordCount=99" in q and "Estanys" in q


def test_parse_estanys_sorts_named_first_then_altitude():
    rows = estanys.parse_estanys(PAYLOAD)
    assert len(rows) == 3  # one dropped (no centroid)
    # named first, highest altitude first; the anonymous one last
    assert [r["nom"] for r in rows] == ["Estany Mort", "Estany de Creussans", None]
    assert rows[0]["altitud_m"] == 2507 and rows[0]["area_m2"] == 8000
    assert rows[-1]["anonim"] is True and rows[-1]["nom"] is None


def test_estanys_filters_and_totals():
    client = FakeClient(payload=PAYLOAD)
    out = tools.estanys_andorra(client=client)
    assert out["total"] == 3 and out["total_amb_nom"] == 2 and out["count"] == 3
    assert estanys.estanys(nomes_amb_nom=True, client=FakeClient(payload=PAYLOAD))["total"] == 2
    assert estanys.estanys(query="creussans", client=FakeClient(payload=PAYLOAD))["total"] == 1
    assert estanys.estanys(limit=1, client=FakeClient(payload=PAYLOAD))["count"] == 1
