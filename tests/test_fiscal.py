from __future__ import annotations

from datetime import date

from andorra_cli.packs import fiscal


def test_window_month_lengths_and_february():
    assert fiscal._window(2025, 1, 1)[1] == date(2025, 1, 31)   # 31-day
    assert fiscal._window(2025, 9, 9)[1] == date(2025, 9, 30)   # 30-day
    assert fiscal._window(2025, 2, 2)[1] == date(2025, 2, 28)   # non-leap Feb (all fail → init)
    assert fiscal._window(2024, 2, 2)[1] == date(2024, 2, 29)   # leap Feb
    assert fiscal._window(2025, 4, 4)[0] == date(2025, 4, 1)


def test_calendari_structure():
    cal = fiscal.calendari(2026, today=date(2026, 1, 1))
    imposts = {e["impost"] for e in cal}
    assert {"IRPF", "IGI", "Impost de societats"} <= imposts
    irpf = next(e for e in cal if e["impost"] == "IRPF")
    assert irpf["periodes"][0] == {"inici": "2026-04-01", "fi": "2026-09-30"}
    igi = next(e for e in cal if e["impost"] == "IGI")
    assert len(igi["periodes"]) == 4


def test_propers_open_upcoming_and_excludes_past():
    items = fiscal.propers(date(2026, 5, 1))
    # IRPF window (apr-sep) is open on 1 May
    irpf = next(i for i in items if i["impost"] == "IRPF")
    assert irpf["obert"] is True
    # the Jan IGI window (already closed) is not listed
    assert not any(i["impost"] == "IGI" and i["fi"] == "2026-01-31" for i in items)
    # sorted by deadline
    assert [i["fi"] for i in items] == sorted(i["fi"] for i in items)
    # a later-in-year reference still yields the Jan-next windows ahead (none past-only)
    assert all(i["fi"] >= "2026-05-01" for i in items)
