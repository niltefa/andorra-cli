from __future__ import annotations

from andorra_cli.packs import carburants
from tests.conftest import FakeClient


def _feat(nom, tipus, preu, parroquia, marca, ring=True):
    geom = {"rings": [[[1.5, 42.5], [1.6, 42.5], [1.6, 42.6], [1.5, 42.5]]]} if ring else None
    return {
        "attributes": {
            "NOM": nom,
            "Tipus_carburant": tipus,
            "PREU": preu,
            "Parroquia": parroquia,
            "Marca_importador": marca,
            "Denominacio_distribuidor": "DIST",
        },
        "geometry": geom,
    }


PAYLOAD = {
    "features": [
        _feat("Arap-BP", "Gasolina sense plom 95 octans", 1.337, "Andorra la Vella", "BP"),
        _feat("Shell SJ", "Gasolina sense plom 95 octans", 1.401, "Sant Julià de Lòria", "SHELL"),
        _feat("Repsol Encamp", "Gasoil de locomoció", 1.618, "Encamp", "REPSOL"),
        _feat("Arap-BP", "Gasoil de locomoció", 1.629, "Andorra la Vella", "BP"),
        _feat("Totgas", "GLP", 0.95, "La Massana", None, ring=False),
        {"attributes": {"NOM": "Sense preu", "Tipus_carburant": "SP95", "PREU": None}},  # skipped
    ]
}


def test_code_known_and_fallback():
    assert carburants._code("Gasolina sense plom 95 octans") == "SP95"
    assert carburants._code("Quelcom nou") == "Quelcom nou"


def test_parse_skips_priceless_sorts_and_maps():
    rows = carburants.parse(PAYLOAD["features"])
    assert all(r["preu"] is not None for r in rows)
    assert len(rows) == 5  # the priceless row is dropped
    # sorted by (code, price): Calefacció? no — codes present: Gasoil, GLP, SP95
    sp95 = [r for r in rows if r["codi"] == "SP95"]
    assert [r["preu"] for r in sp95] == [1.337, 1.401]  # cheapest first
    first = sp95[0]
    assert first["estacio"] == "Arap-BP" and first["marca"] == "BP"
    assert first["parroquia"] == "Andorra la Vella"
    # polygon centroid gives coordinates; a geometry-less row gives None
    assert first["lat"] is not None and first["lon"] is not None
    glp = next(r for r in rows if r["codi"] == "GLP")
    assert glp["lat"] is None and glp["marca"] is None


def test_fetch_uses_arcgis_and_parses():
    rows = carburants.fetch(client=FakeClient(payload=PAYLOAD))
    assert len(rows) == 5 and rows[0]["codi"] <= rows[-1]["codi"]


def test_filtra_by_fuel_parish_brand():
    rows = carburants.fetch(client=FakeClient(payload=PAYLOAD))
    # by fuel code
    assert {r["estacio"] for r in carburants.filtra(rows, carburant="SP95")} == {"Arap-BP", "Shell SJ"}
    # by fuel full name
    assert carburants.filtra(rows, carburant="locomoció")[0]["codi"] == "Gasoil"
    # by parish
    assert all(r["parroquia"] == "Encamp" for r in carburants.filtra(rows, parish="encamp"))
    # by brand
    assert all(r["marca"] == "BP" for r in carburants.filtra(rows, marca="bp"))


def test_resum_cheapest_per_fuel():
    rows = carburants.fetch(client=FakeClient(payload=PAYLOAD))
    best = carburants.resum(rows)
    by_code = {r["codi"]: r for r in best}
    assert by_code["SP95"]["preu"] == 1.337 and by_code["SP95"]["estacio"] == "Arap-BP"
    assert by_code["Gasoil"]["preu"] == 1.618 and by_code["Gasoil"]["estacio"] == "Repsol Encamp"
    assert by_code["GLP"]["preu"] == 0.95
    # one entry per fuel code, ordered by code
    assert [r["codi"] for r in best] == sorted(by_code)
