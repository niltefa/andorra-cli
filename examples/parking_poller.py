#!/usr/bin/env python3
"""Example deployment cron: keep the car-park trend warm.

``ocupacio_aparcaments`` reports, per Andorra la Vella car park, the live free
spaces and a TREND (filling up / emptying) compared with the *previous* reading,
which it keeps in a small history cache. If only real user queries ever write that
cache, a trend appears solely when someone asks twice. Polling the tool on a timer
keeps the cache fresh, so any single query can show a trend against a reading at
most a few minutes old.

Run it from cron every few minutes, e.g.::

    */5 * * * * ANDORRA_PARKING_HISTORY=/var/lib/andorra-cli/parking_history.json \\
                /path/to/venv/bin/python /path/to/parking_poller.py

Point ``ANDORRA_PARKING_HISTORY`` (or ``ANDORRA_CLI_DATA``) at the SAME path your
MCP server / CLI uses, so both read and write one cache. Nothing private is
stored — only the free-space counts per car park.
"""
from __future__ import annotations


def main() -> int:
    from andorra_cli import tools  # requires the andorra-cli package on the path

    out = tools.ocupacio_aparcaments()
    print(
        "parking poll ok:",
        out.get("count"),
        "parks,",
        out.get("total_lliures"),
        "/",
        out.get("total_places"),
        "free",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
