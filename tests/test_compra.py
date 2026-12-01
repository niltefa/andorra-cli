from __future__ import annotations

from andorra_cli.packs import compra
from tests.conftest import FakeClient

#: Overpass payload with a gym, a sports centre, a supermarket, a clothes shop and a
#: lawyer's office (which must NOT appear in any of the three views).
PAYLOAD = {
    "elements": [
        {"lat": 42.50, "lon": 1.52, "tags": {"name": "Gym Fit", "leisure": "fitness_centre"}},
        {"lat": 42.51, "lon": 1.53, "tags": {"name": "Centre Esportiu", "leisure": "sports_centre"}},
        {"lat": 42.52, "lon": 1.54, "tags": {"name": "Supermercat Casa", "shop": "supermarket",
                                             "addr:city": "Encamp"}},
        {"lat": 42.53, "lon": 1.55, "tags": {"name": "Moda XY", "shop": "clothes"}},
        {"lat": 42.54, "lon": 1.56, "tags": {"name": "Advocats Z", "office": "lawyer"}},
    ]
}


def _client():
    return FakeClient(payload=PAYLOAD)


def test_gimnasos_gym_and_sports_centre():
    rows = compra.gimnasos(client=_client())
    noms = {r["nom"] for r in rows}
    assert noms == {"Gym Fit", "Centre Esportiu"}  # office/shops excluded
    assert all(r["categoria"] in compra.GIMNAS_CATEGORIES for r in rows)


def test_supermercats_only_supermarkets():
    rows = compra.supermercats(client=_client())
    assert len(rows) == 1 and rows[0]["nom"] == "Supermercat Casa"
    assert rows[0]["categoria"] == "Supermercat"


def test_botigues_all_shops_and_by_type():
    allshops = compra.botigues(client=_client())
    # both the supermarket and the clothes shop are "Comerç"; the gym/office are not
    assert {r["nom"] for r in allshops} == {"Supermercat Casa", "Moda XY"}
    roba = compra.botigues("roba", client=_client())
    assert len(roba) == 1 and roba[0]["nom"] == "Moda XY"
    assert compra.botigues("inexistent", client=_client()) == []


def test_limit_caps_results():
    assert compra.gimnasos(limit=1, client=_client()) == compra.gimnasos(client=_client())[:1]


def test_preus_info_is_honest_no_invented_prices():
    info = compra.PREUS_INFO
    assert info["preus_reals_en_linia"]["web"].startswith("https://")
    assert "no" in info["nota"].lower()
    # never states a concrete price
    assert "€" not in str(info)
