from __future__ import annotations

from datetime import date

from andorra_cli.packs import festius


def test_easter_known_years():
    assert festius.easter(2026) == date(2026, 4, 5)
    assert festius.easter(2024) == date(2024, 3, 31)


def test_festius_year():
    fs = festius.festius(2026)
    assert len(fs) == len(festius.FIXED) + 3
    dates = [f["data"] for f in fs]
    assert dates == sorted(dates)                       # sorted
    assert "2026-01-01" in dates and "2026-09-08" in dates
    assert "2026-04-03" in dates                        # Divendres Sant (Easter-2)
    assert {f["tipus"] for f in fs} == {"fix", "mòbil"}


def test_propers_within_and_across_year():
    mid = festius.propers(date(2026, 6, 1), n=3)
    assert len(mid) == 3 and mid[0]["data"] >= "2026-06-01"
    # near year-end: must roll into next year to gather n
    end = festius.propers(date(2026, 12, 27), n=3)
    assert len(end) == 3 and end[-1]["data"].startswith("2027")
