from __future__ import annotations

from andorra_cli import alerts


def test_watch_store_add_list_remove(tmp_path):
    store = alerts.WatchStore(str(tmp_path / "w.json"), clock=lambda: 1_700_000_000.0)
    watch = store.add("joc", organism="03. Govern", label="Joc")
    assert watch["id"].startswith("w") and watch["since"] == "2023-11-14" and watch["label"] == "Joc"
    assert len(store.list()) == 1
    assert store.remove(watch["id"]) is True and store.list() == []
    assert store.remove("nope") is False


def test_watch_store_default_label(tmp_path):
    store = alerts.WatchStore(str(tmp_path / "w.json"), clock=lambda: 1.0)
    assert store.add("pressupost")["label"] == "pressupost"
    assert store.add(None)["label"] == "BOPA"


def test_jsonfile_missing_returns_default(tmp_path):
    assert alerts._JsonFile(str(tmp_path / "nope.json")).read([]) == []


def test_seen_store_roundtrip(tmp_path):
    seen = alerts.SeenStore(str(tmp_path / "s.json"))
    assert seen.load() == set()
    seen.save({"a", "b"})
    assert seen.load() == {"a", "b"}


def test_check_watches(tmp_path):
    store = alerts.WatchStore(str(tmp_path / "w.json"), clock=lambda: 1_700_000_000.0)
    store.add("joc", label="Joc")  # since 2023-11-14
    seen = alerts.SeenStore(str(tmp_path / "s.json"))
    notified: list[str] = []

    def search(query, **kwargs):
        return {
            "documents": [
                {"doc_id": "D1", "date": "2023-12-01", "title": "Nou decret", "organism": "Govern", "url": "u1"},
                {"doc_id": "D2", "date": "2020-01-01", "title": "Vell", "url": "u2"},
                {"doc_id": "", "date": "2024-01-01", "title": "Sense id"},
            ]
        }

    fresh = alerts.check_watches(store, seen, search=search, notify=lambda w, d: notified.append(d["doc_id"]))
    assert [f["doc"]["doc_id"] for f in fresh] == ["D1"] and notified == ["D1"]
    # second run: D1 is now seen -> nothing fresh
    assert alerts.check_watches(store, seen, search=search, notify=lambda w, d: notified.append(d["doc_id"])) == []
