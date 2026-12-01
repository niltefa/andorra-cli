from __future__ import annotations

from andorra_cli.core.models import Article, Event, Place, Source


def test_article_to_dict_drops_sort_key():
    a = Article(
        title="T",
        url="u",
        source="s",
        source_name="S",
        summary="sum",
        category="c",
        published="2026-11-23T20:00:00",
        published_ts=123.0,
    )
    d = a.to_dict()
    assert "published_ts" not in d
    assert d["title"] == "T" and d["published"] == "2026-11-23T20:00:00"


def test_source_to_dict():
    assert Source("k", "N", "https://x").to_dict()["key"] == "k"


def test_event_to_dict():
    e = Event(title="T", url="u", source="agenda", start="avui", location="Encamp", parish="Encamp")
    assert e.to_dict()["parish"] == "Encamp"


def test_place_to_dict_defaults_tags():
    p = Place(name="Bar", kind="bar")
    d = p.to_dict()
    assert d["tags"] == {} and d["name"] == "Bar"
