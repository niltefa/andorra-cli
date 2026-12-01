from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import arbres
from tests.conftest import FakeClient


def _tree(nom, topo, parr, rao, edat, alc, per, lat, lon):
    return {
        "attributes": {"nom": nom, "toponímia": topo, "parròquia": parr, "raó": rao,
                       "edat": edat, "alçada": alc, "perímetre": per},
        "geometry": {"x": lon, "y": lat},
    }


PAYLOAD = {
    "features": [
        _tree("Sequoia d'Andorra la Vella", "C/ Pompeu Fabra", "Andorra la Vella",
              "Espècie ornamental.  ARBRE TALAT.", "50-100", 24.0, 0, 42.507, 1.526),
        _tree(" ", "Camí de la Llacuna", "Andorra la Vella",
              "Dimensions considerables\r\ni bon port.", "50-100", 13.6, 182, 42.509, 1.520),
        _tree(" ", "  ", "Encamp", "x", "100-150", 0, 0, None, None),  # no name/topo -> dropped
    ]
}


def test_fold_clean_num_helpers():
    assert arbres._fold("Parròquia") == "parroquia"
    assert arbres._clean("a\r\n b") == "a b" and arbres._clean("  ") is None
    assert arbres._clean(None) is None and arbres._clean(7) is None
    assert arbres._num(24.0) == 24.0 and arbres._num(0) is None and arbres._num("x") is None


def test_build_query_wgs84():
    q = arbres.build_query(limit=100)
    assert "outSR=4326" in q and "outFields=*" in q and "resultRecordCount=100" in q


def test_parse_arbres_fields_and_fallback_name():
    rows = arbres.parse_arbres(PAYLOAD)
    assert len(rows) == 2  # third has no name/toponym -> dropped
    # name falls back to toponym when 'nom' is blank
    assert rows[0]["nom"] == "Camí de la Llacuna"  # sorted by name within parish
    llacuna = next(r for r in rows if r["nom"] == "Camí de la Llacuna")
    assert llacuna["perimetre_cm"] == 182 and llacuna["alcada_m"] == 13.6
    assert llacuna["rao"] == "Dimensions considerables i bon port."  # whitespace collapsed
    sequoia = next(r for r in rows if r["nom"].startswith("Sequoia"))
    assert sequoia["perimetre_cm"] is None  # 0 -> None
    assert sequoia["lat"] == 42.507


def test_arbres_filters():
    client = FakeClient(payload=PAYLOAD)
    out = tools.arbres_singulars(client=client)
    assert out["total"] == 2 and out["count"] == 2
    assert arbres.arbres(parroquia="andorra", client=FakeClient(payload=PAYLOAD))["total"] == 2
    assert arbres.arbres(query="sequoia", client=FakeClient(payload=PAYLOAD))["total"] == 1
    assert arbres.arbres(query="llacuna", client=FakeClient(payload=PAYLOAD))["total"] == 1  # toponym match
    assert arbres.arbres(limit=1, client=FakeClient(payload=PAYLOAD))["count"] == 1
