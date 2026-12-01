"""BOPA alerts — standing watches over the Official Gazette.

A small JSON-backed store of watch criteria plus a set of already-seen document
ids. A poller (run by cron) searches openbopa for each watch and notifies about
documents published on or after the watch's creation date that it has not seen
before. Matching and de-duplication are pure and tested; the search backend, the
notifier and the clock are injected, and file I/O is isolated in ``_JsonFile``.
"""
from __future__ import annotations

import json
import os
import time


class _JsonFile:
    """A tiny JSON file with atomic writes and a safe default on read."""

    def __init__(self, path: str) -> None:
        self.path = path

    def read(self, default):
        try:
            with open(self.path, encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, ValueError):
            return default

    def write(self, data) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False)
        os.replace(tmp, self.path)


class WatchStore:
    """Persisted list of BOPA watch criteria."""

    def __init__(self, path: str, *, clock=time.time) -> None:
        self._file = _JsonFile(path)
        self._clock = clock

    def list(self) -> list[dict]:
        return self._file.read([])

    def add(
        self,
        query: str | None,
        *,
        year: int | None = None,
        organism: str | None = None,
        topic: str | None = None,
        label: str = "",
    ) -> dict:
        now = self._clock()
        watch = {
            "id": "w" + format(int(now * 1000), "x"),
            "query": query,
            "year": year,
            "organism": organism,
            "topic": topic,
            "label": label or query or "BOPA",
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


class SeenStore:
    """Persisted set of document ids already notified."""

    def __init__(self, path: str) -> None:
        self._file = _JsonFile(path)

    def load(self) -> set[str]:
        return set(self._file.read([]))

    def save(self, seen) -> None:
        self._file.write(sorted(seen))


def check_watches(watch_store: WatchStore, seen_store: SeenStore, *, search, notify, size: int = 15) -> list[dict]:
    """Search each watch; notify about new, recent, unseen documents.

    *search* has the :func:`andorra_cli.packs.bopa.search` signature; *notify* is
    ``notify(watch_dict, doc_dict)``. Returns the list of fresh ``{watch, doc}``.
    """
    seen = seen_store.load()
    fresh: list[dict] = []
    for watch in watch_store.list():
        result = search(
            watch.get("query") or None,
            year=watch.get("year"),
            organism=watch.get("organism"),
            topic=watch.get("topic"),
            size=size,
        )
        for doc in result.get("documents", []):
            doc_id = doc.get("doc_id")
            if not doc_id or doc_id in seen:
                continue
            if (doc.get("date") or "") < (watch.get("since") or ""):
                continue
            seen.add(doc_id)
            fresh.append({"watch": watch, "doc": doc})
            notify(watch, doc)
    seen_store.save(seen)
    return fresh
