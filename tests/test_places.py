from __future__ import annotations

import pytest

from andorra_cli.core import http
from andorra_cli.packs import places
from tests.conftest import FakeClient


class SeqClient:
    """Returns/raises a scripted sequence across successive get_json calls."""

    def __init__(self, results):
        self.results = list(results)
        self.calls = 0

    def get_json(self, url, **kwargs):
        result = self.results[self.calls]
        self.calls += 1
        if isinstance(result, Exception):
            raise result
        return result

PAYLOAD = {
    "elements": [
        {
            "lat": 42.5,
            "lon": 1.5,
            "tags": {
                "name": "Can Benet",
                "addr:street": "Av Meritxell",
                "addr:housenumber": "10",
                "addr:city": "Andorra la Vella",
                "cuisine": "catalan",
                "phone": "+376 800000",
                "website": "http://canbenet.ad",
            },
        },
        {
            "center": {"lat": 42.6, "lon": 1.6},
            "tags": {
                "name": "Pizzeria",
                "addr:street": "Carrer Gran",
                "contact:phone": "+376 810000",
                "contact:website": "http://pizza.ad",
            },
        },
        {"lat": 1.0, "lon": 2.0, "tags": {"name": "Kiosk"}},
        {"tags": {}},  # no name -> skipped
    ]
}


def test_build_query_valid_invalid_custom():
    assert '"amenity"="restaurant"' in places.build_query("unknown-kind")
    assert '"amenity"="cafe"' in places.build_query("cafe")


def test_parse_overpass_variants():
    parsed = places.parse_overpass(PAYLOAD, "restaurant")
    assert [p.name for p in parsed] == ["Can Benet", "Pizzeria", "Kiosk"]
    benet = parsed[0]
    assert benet.address == "Av Meritxell 10"
    assert benet.lat == 42.5
    pizza = parsed[1]
    assert pizza.lat == 42.6  # from center fallback
    assert pizza.address == "Carrer Gran"  # street only
    assert pizza.phone == "+376 810000"  # contact:phone fallback
    kiosk = parsed[2]
    assert kiosk.address is None and kiosk.phone is None


def test_search_filters_and_sorts():
    client = FakeClient(payload=PAYLOAD)
    by_name = places.search(query="pizz", client=client)
    assert [p.name for p in by_name] == ["Pizzeria"]

    by_cuisine = places.search(query="catalan", client=client)
    assert [p.name for p in by_cuisine] == ["Can Benet"]

    by_parish = places.search(parish="andorra", client=client)
    assert [p.name for p in by_parish] == ["Can Benet"]

    limited = places.search(limit=1, client=client)
    assert [p.name for p in limited] == ["Can Benet"]  # sorted, first


def test_falls_back_to_next_endpoint():
    client = SeqClient([http.HttpError("first down"), PAYLOAD])
    result = places.search(client=client, endpoints=("a", "b"))
    assert client.calls == 2 and [p.name for p in result] == ["Can Benet", "Kiosk", "Pizzeria"]


def test_all_endpoints_fail_raises_last_error():
    client = SeqClient([http.HttpError("a"), http.HttpError("b")])
    with pytest.raises(http.HttpError):
        places.search(client=client, endpoints=("a", "b"))


def test_no_endpoints_raises():
    with pytest.raises(http.HttpError):
        places.search(client=FakeClient(payload=PAYLOAD), endpoints=())


PICNIC_PAYLOAD = {
    "elements": [
        {"lat": 42.55, "lon": 1.52, "tags": {"name": "Berenador de Besurt", "tourism": "picnic_site"}},
        {"center": {"lat": 42.56, "lon": 1.60}, "tags": {"amenity": "bbq"}},  # anon bbq
        {"lat": 42.57, "lon": 1.61, "tags": {"leisure": "firepit"}},          # anon firepit
        {"lat": 42.58, "lon": 1.62, "tags": {"leisure": "picnic_table"}},     # anon table
        {"tags": {"name": "Sense coords", "tourism": "picnic_site"}},         # no coords -> skip
    ]
}


def test_build_picnic_query_covers_all_tags():
    q = places.build_picnic_query()
    for key, val in places.PICNIC_SELECTORS:
        assert f'"{key}"="{val}"' in q
    assert q.startswith("[out:json]") and "nwr[" in q


def test_picnic_kind_each_branch_and_fallback():
    assert places._picnic_kind({"tourism": "picnic_site"}) == "picnic_site"
    assert places._picnic_kind({"amenity": "bbq"}) == "bbq"
    assert places._picnic_kind({"leisure": "firepit"}) == "firepit"
    assert places._picnic_kind({"leisure": "picnic_table"}) == "picnic_table"
    assert places._picnic_kind({"amenity": "cafe"}) == "picnic_site"  # fallback


def test_parse_picnic_named_first_and_skips_coordless():
    rows = places.parse_picnic(PICNIC_PAYLOAD)
    assert len(rows) == 4  # the coord-less one is skipped
    assert rows[0]["nom"] == "Berenador de Besurt" and rows[0]["anonim"] is False
    assert rows[0]["tipus"] == "Berenador"
    anon = rows[1]
    assert anon["anonim"] is True and anon["nom"] == anon["tipus"]
    assert {r["tipus"] for r in rows} == {"Berenador", "Barbacoa", "Foc a terra", "Taula de pícnic"}


def test_picnic_sites_fallback_and_limit():
    client = SeqClient([http.HttpError("down"), PICNIC_PAYLOAD])
    rows = places.picnic_sites(client=client, endpoints=("a", "b"), limit=2)
    assert client.calls == 2 and len(rows) == 2 and rows[0]["nom"] == "Berenador de Besurt"


def test_picnic_sites_all_fail_raises():
    client = SeqClient([http.HttpError("a"), http.HttpError("b")])
    with pytest.raises(http.HttpError):
        places.picnic_sites(client=client, endpoints=("a", "b"))


def test_picnic_sites_no_endpoints_raises():
    with pytest.raises(http.HttpError):
        places.picnic_sites(client=FakeClient(payload=PICNIC_PAYLOAD), endpoints=())
