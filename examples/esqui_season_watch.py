#!/usr/bin/env python3
"""Example deployment cron: remind yourself to wire LIVE ski-slope status.

Andorra's resorts serve their live slope status (snow depth, open slopes and
lifts) through a JavaScript widget, with no stable public API to verify a parser
against while the resorts are closed. So this one-off reminder fires once the
season should have opened, so you build and verify that integration against real
data (the ``esqui`` pack already serves the live Feratel webcams meanwhile).

Wire it from cron, e.g. daily in December::

    0 9 1-15 12 * /usr/bin/python3 /path/to/esqui_season_watch.py

Nothing here is Andorra-CLI specific or private: paths come from the environment
and ``notify`` is a stub you point at your own channel (Telegram, email, webhook).
"""
from __future__ import annotations

import datetime as dt
import os

#: The season usually opens the first weekend of December.
TARGET = dt.date(int(os.environ.get("ANDORRA_SKI_SEASON_YEAR", "2026")), 12, 5)

#: A once-only flag so the reminder fires a single time, then stops.
FLAG = os.path.join(os.environ.get("ANDORRA_CLI_DATA", "./data"), "esqui_season_notified")

MESSAGE = (
    "Ski season should be open now: you can integrate LIVE slope status "
    "(snow depth, open slopes and lifts) against real data from the resort's "
    "widget. The live webcams already work."
)


def notify(text: str) -> None:
    """Send the reminder. Replace with your own channel (Telegram/email/webhook)."""
    print(text)


def main() -> int:
    if os.path.exists(FLAG) or dt.date.today() < TARGET:
        return 0
    notify(MESSAGE)
    os.makedirs(os.path.dirname(FLAG) or ".", exist_ok=True)
    with open(FLAG, "w", encoding="utf-8") as handle:
        handle.write(dt.datetime.now().isoformat())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
