from __future__ import annotations

import pytest

from andorra_cli.packs import events
from tests.conftest import FakeClient, load

SETMANA = events.SOURCES["setmana"].url
AVUI = events.SOURCES["avui"].url


def test_parse_feed_extracts_date_and_parish():
    parsed = events.parse_feed(load("agenda_sample.xml"), events.SOURCES["setmana"])
    assert len(parsed) == 2  # third item has empty title
    assert parsed[0].start == "Dilluns 16 de novembre del 2026"
    assert parsed[0].parish == "Encamp"
    assert parsed[1].location == "Ciutat Desconeguda"
    assert parsed[1].parish is None  # not one of the seven parishes


def test_extract_without_bold_or_location():
    assert events._extract("just plain text with no markup") == (None, None)


def test_extract_skips_empty_segment():
    start, location = events._extract("<b>Dia</b><br/><br/>Encamp")
    assert start == "Dia" and location == "Encamp"


def test_upcoming_explicit_valid_source():
    client = FakeClient(bodies={SETMANA: load("agenda_sample.xml")})
    assert events.upcoming(sources=["setmana"], client=client, cache_path=None)


def test_upcoming_filters():
    client = FakeClient(bodies={SETMANA: load("agenda_sample.xml"), AVUI: b"<rss><channel></channel></rss>"})
    by_parish = events.upcoming(parish="encamp", client=client, cache_path=None)
    assert len(by_parish) == 1 and by_parish[0].parish == "Encamp"

    by_query = events.upcoming(query="concert", client=client, cache_path=None)
    assert len(by_query) == 1 and "Concert" in by_query[0].title

    limited = events.upcoming(limit=1, client=client, cache_path=None)
    assert len(limited) == 1


def test_upcoming_skips_failures():
    client = FakeClient(bodies={AVUI: b"<<bad"}, raise_for={SETMANA})
    assert events.upcoming(client=client, cache_path=None) == []


def test_resolve_unknown_source():
    with pytest.raises(KeyError):
        events.upcoming(sources=["nope"], client=FakeClient(), cache_path=None)


# --- eventlab headless-render cache ---------------------------------------

CACHE_PAYLOAD = {
    "generat": "2026-11-28T06:00:00Z",
    "font": "eventlab.ad",
    "esdeveniments": [
        {"titol": "Concert de Nadal", "url": "https://eventlab.ad/events/x1",
         "data": "2026-12-10", "hora": "20:00",
         "lloc": "Auditori Nacional, Ordino", "origen": "agenda-ad"},
        {"titol": "Cinema infantil", "url": "https://eventlab.ad/events/x2",
         "data": "2026-12-11", "lloc": "Cinemes illa Carlemany", "origen": "cinemesilla"},
        {"titol": "", "url": "https://eventlab.ad/events/x3", "data": "2026-12-12"},  # no title → skip
        {"titol": "Sense enllaç", "url": "", "data": "2026-12-12"},  # no url → skip
        {"titol": "Nomes hora", "url": "https://eventlab.ad/events/x4", "hora": "09:00"},  # no date
    ],
}


def test_parse_cache_fields_and_skips():
    evs = events.parse_cache(CACHE_PAYLOAD)
    assert [e.title for e in evs] == ["Concert de Nadal", "Cinema infantil", "Nomes hora"]
    first = evs[0]
    assert first.start == "2026-12-10 20:00" and first.parish == "Ordino"
    assert first.source == "eventlab" and first.category == "agenda-ad"
    assert evs[1].start == "2026-12-11" and evs[1].parish is None  # date only, no parish
    assert evs[2].start == "09:00"  # hora only, no date


def test_load_cache_reads_file(tmp_path):
    import json
    p = tmp_path / "cache.json"
    p.write_text(json.dumps(CACHE_PAYLOAD), encoding="utf-8")
    assert len(events.load_cache(str(p))) == 3


def test_load_cache_missing_or_bad(tmp_path):
    assert events.load_cache(None) == []
    assert events.load_cache(str(tmp_path / "nope.json")) == []
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert events.load_cache(str(bad)) == []


def test_upcoming_merges_cache_and_dedupes(tmp_path):
    import json
    # RSS yields "Concert de Nadal a Encamp"; cache has a different-cased repeat + extras
    p = tmp_path / "cache.json"
    payload = {"esdeveniments": [
        {"titol": "CONCERT de tardor", "url": "https://eventlab.ad/events/dup", "data": "2026-12-10"},
        {"titol": "Fira de Sant Andreu", "url": "https://eventlab.ad/events/fira", "data": "2026-12-10"},
    ]}
    p.write_text(json.dumps(payload), encoding="utf-8")
    client = FakeClient(bodies={SETMANA: load("agenda_sample.xml"), AVUI: b"<rss><channel></channel></rss>"})
    titles = [e.title for e in events.upcoming(client=client, cache_path=str(p), limit=50)]
    assert "Fira de Sant Andreu" in titles  # new cache event merged in
    # the cache 'CONCERT de tardor' duplicate of the RSS 'Concert de tardor' appears once
    assert sum(1 for t in titles if t.lower() == "concert de tardor") == 1
