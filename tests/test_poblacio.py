from __future__ import annotations

from andorra_cli.packs import poblacio
from tests.conftest import FakeClient

_NAME = "població"  # the dataset's name field: "població" (precomposed ó)

ROWS = {"features": [
    {"attributes": {_NAME: " Aixirivall ", "parroquia": "Sant Julià de Lòria",
                    "pob_2003": 581, "pob_2010": 776, "pob_2025": 1095}},
    {"attributes": {_NAME: "El Vilar", "parroquia": "Canillo", "pob_2025": 7, "pob_2010": 9}},
    {"attributes": {_NAME: "  ", "parroquia": "X", "pob_2025": 999}},  # no name -> dropped
]}


def test_parse_and_series():
    data = poblacio.parse([f["attributes"] for f in ROWS["features"]])
    assert len(data) == 2
    a = data[0]
    assert a["poblacio"] == "Aixirivall" and a["actual"] == 1095
    assert a["serie"][2003] == 581 and a["serie"][2025] == 1095 and 2011 not in a["serie"]


def test_poblacions_sorted_by_current():
    data = poblacio.poblacions(client=FakeClient(payload=ROWS))
    assert [d["poblacio"] for d in data] == ["Aixirivall", "El Vilar"]  # 1095 > 7


def test_per_parroquia_aggregates():
    agg = poblacio.per_parroquia(client=FakeClient(payload=ROWS))
    key = f"poblacio_{poblacio.LATEST}"
    totals = {r["parroquia"]: r[key] for r in agg}
    assert totals["Sant Julià de Lòria"] == 1095 and totals["Canillo"] == 7
    assert agg[0]["parroquia"] == "Sant Julià de Lòria"  # largest first
