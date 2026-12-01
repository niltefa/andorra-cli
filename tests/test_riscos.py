from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import riscos
from tests.conftest import FakeClient


def _res(layer, perill):
    return {"layerName": layer, "attributes": {"PERILL": perill, "T_PERILL": "x"}}


IDENT = {
    "results": [
        _res("Zona d'estudi", None),              # skipped (study area)
        _res("Perillositat màxima", "alta"),      # skipped (combined max)
        _res("Caiguda de blocs", "alta"),
        _res("Caiguda de blocs", "mitja"),        # same type, lower -> dropped (keep max)
        _res("Corrents d'arrossegalls", "molt baixa"),
        _res("Esllavissades superficials", "  "),  # blank level -> skipped
    ]
}


def test_fold_clean_ordre_helpers():
    assert riscos._fold("Perillositat màxima") == "perillositat maxima"
    assert riscos._clean("  ") is None and riscos._clean(3) is None
    assert riscos._ordre("molt alta") > riscos._ordre("alta") > riscos._ordre("molt baixa")
    assert riscos._ordre("desconegut") == 0 and riscos._ordre(None) == 0


def test_identify_url():
    u = riscos.identify_url(42.46, 1.49)
    assert "/identify?" in u and "esriGeometryPoint" in u and "sr=4326" in u and "layers=all" in u


def test_parse_riscos_keeps_max_per_type_and_sorts():
    rows = riscos.parse_riscos(IDENT)
    # study-area + combined-max skipped; one per type; worst first
    assert [r["tipus"] for r in rows] == ["Caiguda de blocs", "Corrents d'arrossegalls"]
    assert rows[0]["nivell"] == "alta"  # the 'mitja' duplicate was dropped
    assert rows[1]["nivell"] == "molt baixa"


def test_riscos_tool_with_data():
    out = tools.riscos_geologics(42.572, 1.488, client=FakeClient(payload=IDENT))
    assert out["count"] == 2 and out["nivell_maxim"] == "alta"
    assert out["lat"] == 42.572 and "oficial" in out["nota"]


def test_riscos_no_coverage():
    out = riscos.riscos(42.50, 1.52, client=FakeClient(payload={"results": []}))
    assert out["count"] == 0 and out["nivell_maxim"] is None and "No hi ha dades" in out["nota"]
