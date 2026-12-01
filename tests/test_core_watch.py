from __future__ import annotations

import pytest

from andorra_cli.core import watch
from andorra_cli.core.watch import Criterion, Watch


def test_test_operators():
    assert watch.test("Hola Encamp", "contains", "encamp")
    assert not watch.test(None, "contains", "x")
    assert watch.test(3, "eq", 3)
    assert watch.test("1000", "lte", 1200)
    assert not watch.test(None, "lte", 5)
    assert watch.test("1500", "gte", 1000)
    assert not watch.test("abc", "gte", 1000)
    with pytest.raises(ValueError):
        watch.test(1, "weird", 1)


def test_matches_dict_and_object():
    item = {"parish": "Encamp", "price": "1100"}
    crit = (Criterion("parish", "contains", "encamp"), Criterion("price", "lte", 1200))
    assert watch.matches(item, crit)

    class Obj:
        parish = "Ordino"

    assert not watch.matches(Obj(), (Criterion("parish", "eq", "Encamp"),))


def test_run_notifies_once_per_new_match():
    seen_notifs = []
    w = Watch(
        name="lloguers",
        criteria=(Criterion("price", "lte", 1200),),
        key=lambda it: it["id"],
    )
    items = [
        {"id": "1", "price": "1100"},
        {"id": "2", "price": "1500"},  # filtered out
        {"id": "1", "price": "1100"},  # duplicate
    ]
    fresh = watch.run(w, items, notify=lambda wa, it: seen_notifs.append(it["id"]))
    assert [i["id"] for i in fresh] == ["1"]
    assert seen_notifs == ["1"]
    # Running again yields nothing new.
    assert watch.run(w, items, notify=lambda wa, it: seen_notifs.append(it["id"])) == []
