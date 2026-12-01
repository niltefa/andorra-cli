from __future__ import annotations

from andorra_cli import cita_alerts
from andorra_cli.core import http

RESOLVED = {
    "branch_id": "b1",
    "branch_name": "Immigració",
    "service_id": "s1",
    "service_name": "Renovació",
}


def test_watch_store_add_list_remove(tmp_path):
    path = str(tmp_path / "w.json")
    store = cita_alerts.CitaWatchStore(path, clock=lambda: 1_700_000_000.0)
    watch = store.add(RESOLVED, before="2026-12-31")
    assert watch["id"].startswith("c")
    assert watch["branch_id"] == "b1" and watch["before"] == "2026-12-31"
    assert watch["label"] == "Renovació · Immigració"  # default label

    store2 = cita_alerts.CitaWatchStore(path, clock=lambda: 1_700_000_001.0)
    other = store2.add(RESOLVED, label="El meu avís")
    assert other["label"] == "El meu avís" and other["before"] is None
    assert len(store.list()) == 2

    assert store.remove(watch["id"]) is True
    assert store.remove("nope") is False
    assert len(store.list()) == 1


def test_check_notifies_new_in_window_dates(tmp_path):
    wstore = cita_alerts.CitaWatchStore(str(tmp_path / "w.json"), clock=lambda: 1.0)
    wstore.add(RESOLVED, before="2026-12-15")
    seen = cita_alerts.SeenStore(str(tmp_path / "s.json"))

    calls: list[str] = []

    def available(branch_id, service_id):
        assert (branch_id, service_id) == ("b1", "s1")
        return ["2026-12-10", "2026-12-20"]  # the second is after 'before' → filtered

    fresh = cita_alerts.check_cita_watches(
        wstore, seen, available=available, notify=lambda w, d: calls.append(d)
    )
    assert [f["date"] for f in fresh] == ["2026-12-10"]
    assert calls == ["2026-12-10"]

    # Running again: the date is already seen → nothing new is announced.
    calls.clear()
    fresh2 = cita_alerts.check_cita_watches(
        wstore, seen, available=available, notify=lambda w, d: calls.append(d)
    )
    assert fresh2 == [] and calls == []


def test_check_no_before_fires_and_skips_source_errors(tmp_path):
    wstore = cita_alerts.CitaWatchStore(str(tmp_path / "w.json"), clock=lambda: 2.0)
    wstore.add(RESOLVED)  # no 'before' → any available date fires
    seen = cita_alerts.SeenStore(str(tmp_path / "s.json"))

    fresh = cita_alerts.check_cita_watches(
        wstore, seen, available=lambda b, s: ["2027-01-05"], notify=lambda w, d: None
    )
    assert [f["date"] for f in fresh] == ["2027-01-05"]

    # A watch whose availability can't be read right now is skipped, not fatal.
    wstore2 = cita_alerts.CitaWatchStore(str(tmp_path / "w2.json"), clock=lambda: 3.0)
    wstore2.add(RESOLVED)
    seen2 = cita_alerts.SeenStore(str(tmp_path / "s2.json"))

    def boom(branch_id, service_id):
        raise http.HttpError("qmatic 400")

    assert cita_alerts.check_cita_watches(
        wstore2, seen2, available=boom, notify=lambda w, d: None
    ) == []
