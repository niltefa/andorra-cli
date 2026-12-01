from __future__ import annotations

from andorra_cli.packs import wikiloc


def test_rutes_known_default_and_unknown():
    assert wikiloc.rutes("btt")["url"].endswith("/trails/mountain-biking/andorra")
    assert wikiloc.rutes()["url"].endswith("/trails/hiking/andorra")
    fallback = wikiloc.rutes("nope")
    assert fallback["url"].endswith("/trails/hiking/andorra")  # unknown -> hiking
    assert fallback["totes_les_activitats"] == wikiloc.ALL_URL


def test_activitats_list():
    acts = wikiloc.activitats()
    assert len(acts) == len(wikiloc.ACTIVITATS)
    assert all(a["url"].startswith("https://www.wikiloc.com/trails/") for a in acts)
    assert {a["key"] for a in acts} == set(wikiloc.ACTIVITATS)
