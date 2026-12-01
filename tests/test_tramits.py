from __future__ import annotations

import pytest

from andorra_cli.packs import tramits


def test_catalog_and_categories():
    assert len(tramits.catalog()) == len(tramits.CATALOG)
    cats = tramits.categories()
    assert cats == sorted(cats) and "Impostos" in cats


def test_get_known_and_unknown():
    assert tramits.get("irpf").category == "Impostos"
    with pytest.raises(KeyError):
        tramits.get("nope")


def test_search_filters():
    assert tramits.search() == list(tramits.CATALOG)  # no filters -> all

    by_query = tramits.search("residència")
    assert all("residència" in t.name.lower() or "residència" in t.summary.lower() for t in by_query)
    assert by_query

    by_cat = tramits.search(category="impostos")
    assert {t.key for t in by_cat} == {"irpf", "igi"}

    no_cert = tramits.search(requires_cert=False)
    assert [t.key for t in no_cert] == ["certificat-digital"]

    with_cert = tramits.search(requires_cert=True)
    assert "certificat-digital" not in {t.key for t in with_cert}


def test_tramit_to_dict():
    d = tramits.get("certificat-digital").to_dict()
    assert d["requires_cert"] is False and isinstance(d["steps"], list)
