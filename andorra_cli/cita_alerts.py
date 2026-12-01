"""Cita prèvia alerts — watch Govern appointment availability and notify.

A JSON-backed store of watches (an office + service, optionally a ``before``
target date) plus the set of ``(watch, date)`` slots already announced. A poller
(run by cron) reads live availability from :mod:`andorra_cli.packs.cita` for each
watch and notifies about newly-available dates it has not announced before, so a
resident learns the moment a slot opens — the honest counterpart of "avísame
cuando haya cita": it fires only on availability the official endpoint actually
reports, never an invented one.

Office/service resolution needs the network, so it happens in the tool layer; the
store here is pure (it keeps already-resolved ids). Matching, the ``before``
filter and de-duplication are pure and tested; the availability source, the
notifier and the clock are injected.
"""
from __future__ import annotations

import time

from .alerts import SeenStore, _JsonFile
from .core import http

__all__ = ["CitaWatchStore", "SeenStore", "check_cita_watches"]


class CitaWatchStore:
    """Persisted list of cita prèvia watch criteria (resolved to ids)."""

    def __init__(self, path: str, *, clock=time.time) -> None:
        self._file = _JsonFile(path)
        self._clock = clock

    def list(self) -> list[dict]:
        return self._file.read([])

    def add(self, resolved: dict, *, before: str | None = None, label: str = "") -> dict:
        """Add a watch from a resolved office/service (see :func:`cita.resolve`)."""
        now = self._clock()
        default_label = f"{resolved['service_name']} · {resolved['branch_name']}"
        watch = {
            "id": "c" + format(int(now * 1000), "x"),
            "branch_id": resolved["branch_id"],
            "branch_name": resolved["branch_name"],
            "service_id": resolved["service_id"],
            "service_name": resolved["service_name"],
            "before": before,
            "label": label or default_label,
            "since": time.strftime("%Y-%m-%d", time.gmtime(now)),
        }
        watches = self.list()
        watches.append(watch)
        self._file.write(watches)
        return watch

    def remove(self, watch_id: str) -> bool:
        watches = self.list()
        kept = [w for w in watches if w.get("id") != watch_id]
        self._file.write(kept)
        return len(kept) != len(watches)


def check_cita_watches(
    watch_store: CitaWatchStore,
    seen_store: SeenStore,
    *,
    available,
    notify,
) -> list[dict]:
    """Read live availability per watch; notify about new, in-window, unseen dates.

    *available* has the signature ``available(branch_id, service_id) -> list[str]``
    (ISO ``YYYY-MM-DD`` dates); *notify* is ``notify(watch_dict, date_str)``. A
    watch with a ``before`` target only fires for dates on or before it. A watch
    whose availability can't be read right now is skipped (the next run retries).
    Returns the fresh ``{watch, date}`` list.
    """
    seen = seen_store.load()
    fresh: list[dict] = []
    for watch in watch_store.list():
        try:
            dates = available(watch["branch_id"], watch["service_id"])
        except http.HttpError:
            continue
        before = watch.get("before")
        for day in dates:
            if before and day > before:
                continue
            key = f"{watch['id']}|{day}"
            if key in seen:
                continue
            seen.add(key)
            fresh.append({"watch": watch, "date": day})
            notify(watch, day)
    seen_store.save(seen)
    return fresh
