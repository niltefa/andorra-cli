from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import adreces
from tests.conftest import FakeClient

STREETS = {
    "features": [
        {"attributes": {"THOROUGHFARENAME": "avinguda Meritxell"}},
        {"attributes": {"THOROUGHFARENAME": "camí de les Marrades"}},
        {"attributes": {"THOROUGHFARENAME": "carretera del Coll d'Ordino"}},
        {"attributes": {"THOROUGHFARENAME": "  "}},  # blank -> dropped
    ]
}


def _addr(via, num, parr, poble, cp, lat, lon):
    return {"attributes": {"THOROUGHFARENAME": via, "LD_ADDRESSNUMBER": num,
                           "LD_ADDRESSIDENTIFIERGENERAL": num, "ADMINUNITNAME_2NDORDER": parr,
                           "Poble": poble, "POSTALDESCRIPTOR": cp},
            "geometry": {"x": lon, "y": lat}}


ADDR = {
    "features": [
        _addr("avinguda Meritxell", "23", "Andorra la Vella", "Andorra La Vella", "AD500", 42.5080, 1.5248),
        _addr("avinguda Meritxell", "2", "Andorra la Vella", "Andorra La Vella", "AD500", 42.5075, 1.5260),
        {"attributes": {"THOROUGHFARENAME": "avinguda Meritxell", "LD_ADDRESSNUMBER": "9"},
         "geometry": {}},  # no coords -> dropped
    ]
}

_CLIENT = lambda: FakeClient(jsons={"returnDistinctValues": STREETS, "returnGeometry=true": ADDR})


def test_fold_clean_helpers():
    assert adreces._fold("Camí d'Ordino") == "cami d'ordino"
    assert adreces._clean("  ") is None and adreces._clean(3) is None
    assert adreces._clean(" a  b ") == "a b"


def test_match_streets():
    names = adreces.parse_streets(STREETS)
    assert names == ["avinguda Meritxell", "camí de les Marrades", "carretera del Coll d'Ordino"]
    assert adreces.match_streets(names, "meritxell") == ["avinguda Meritxell"]
    assert adreces.match_streets(names, "cami marrades") == ["camí de les Marrades"]  # accent-free
    assert adreces.match_streets(names, "d'ordino") == ["carretera del Coll d'Ordino"]
    assert adreces.match_streets(names, "") == []  # no tokens
    assert adreces.match_streets(names, "zzz") == []


def test_split_number_and_sql_list():
    assert adreces._split_number("meritxell 23", None) == ("meritxell", "23")
    assert adreces._split_number("meritxell", None) == ("meritxell", None)
    assert adreces._split_number("meritxell", "5") == ("meritxell", "5")  # explicit wins
    assert adreces._sql_list(["a", "d'Enclar"]) == "'a', 'd''Enclar'"  # apostrophe escaped


def test_addresses_url_with_and_without_parish():
    u1 = adreces.addresses_url(["avinguda Meritxell"])
    assert "outSR=4326" in u1 and "LIKE" not in u1 and "ENCAMP" not in u1
    u2 = adreces.addresses_url(["avinguda Meritxell"], parroquia="Encamp")
    assert "LIKE" in u2 and "ENCAMP" in u2  # the parish filter is appended to the where clause


def test_parse_addresses_drops_coordless():
    rows = adreces.parse_addresses(ADDR)
    assert len(rows) == 2 and rows[0]["numero"] == "23" and rows[0]["codi_postal"] == "AD500"


def test_num_key_ordering():
    assert adreces._num_key("23") < adreces._num_key("105")  # numeric, not lexical
    assert adreces._num_key(None) > adreces._num_key("999")  # unknown sorts last
    assert adreces._num_key("s/n")[0] == 0


def test_geocodifica_exact_number():
    out = tools.geocodifica_adreca("avinguda meritxell 23", client=_CLIENT())
    assert out["count"] == 1 and out["resultats"][0]["numero"] == "23"
    assert out["resultats"][0]["lat"] == 42.5080 and out["vies_coincidents"] == ["avinguda Meritxell"]


def test_geocodifica_number_no_match_falls_back_to_all():
    out = adreces.geocodifica("avinguda meritxell 999", client=_CLIENT())
    assert out["count"] == 2  # 999 not present -> all addresses of the street, sorted by number
    assert [r["numero"] for r in out["resultats"]] == ["2", "23"]


def test_geocodifica_no_number_returns_street():
    out = adreces.geocodifica("meritxell", client=_CLIENT())
    assert out["count"] == 2


def test_geocodifica_no_match():
    out = adreces.geocodifica("carrer inexistent zzz", client=_CLIENT())
    assert out["count"] == 0 and out["resultats"] == [] and out["vies_coincidents"] == []
    assert "Cap via" in out["nota"]


# ------------------------------------------------ reverse geocoding ---
REVERSE = {
    "features": [
        _addr("avinguda Meritxell", "23", "Andorra la Vella", "Andorra La Vella", "AD500", 42.5080, 1.5248),
        _addr("avinguda Meritxell", "40", "Andorra la Vella", "Andorra La Vella", "AD500", 42.5090, 1.5248),
        _addr("avinguda Meritxell", "10", "Andorra la Vella", "Andorra La Vella", "AD500", 42.5075, 1.5248),
        {"attributes": {"THOROUGHFARENAME": "X"}, "geometry": {}},  # no coords -> dropped
    ]
}


def test_dist_m_and_reverse_url():
    # ~0.001° of latitude is ~111 m
    assert 100 < adreces._dist_m(42.5080, 1.5248, 42.5090, 1.5248) < 120
    assert adreces._dist_m(42.5, 1.5, 42.5, 1.5) == 0
    u = adreces.reverse_url(42.5, 1.5, radi_m=150)
    assert "distance=150" in u and "esriGeometryPoint" in u and "outSR=4326" in u


def test_inversa_sorts_by_distance():
    out = tools.geocodifica_inversa(42.5080, 1.5248, client=FakeClient(payload=REVERSE))
    assert out["count"] == 3  # the coordless one dropped
    assert [r["numero"] for r in out["resultats"]] == ["23", "10", "40"]  # nearest first
    assert out["resultats"][0]["distancia_m"] == 0 and out["radi_m"] == 250


def test_inversa_empty_has_helpful_note():
    out = adreces.inversa(42.63, 1.45, client=FakeClient(payload={"features": []}))
    assert out["count"] == 0 and "amplia" in out["nota"].lower()
