from __future__ import annotations

import pytest

from andorra_cli.packs import news
from tests.conftest import FakeClient, load

BONDIA = news.SOURCES["bondia"].url
DIARI = news.SOURCES["diari"].url


def test_parse_feed_fields():
    articles = news.parse_feed(load("bondia_sample.xml"), news.SOURCES["bondia"])
    assert len(articles) == 2
    assert articles[0].title == "Pas endavant però més lluny"
    assert articles[0].category == "Política"
    assert articles[0].source_name == "BonDia"
    assert articles[0].published_ts is not None


def test_parse_feed_bad_date_and_missing_fields():
    xml = b"""<rss><channel>
      <item><title>Bad date</title><link>http://x/1</link><pubDate>not a date</pubDate></item>
      <item><title>No link</title></item>
      <item><link>http://x/3</link></item>
    </channel></rss>"""
    articles = news.parse_feed(xml, news.SOURCES["bondia"])
    assert len(articles) == 1
    assert articles[0].published == "not a date"
    assert articles[0].published_ts is None


def test_parse_feed_missing_pubdate():
    xml = b"<rss><channel><item><title>T</title><link>http://x/1</link></item></channel></rss>"
    articles = news.parse_feed(xml, news.SOURCES["bondia"])
    assert articles[0].published is None and articles[0].published_ts is None


def test_latest_merges_sorts_and_limits():
    client = FakeClient(bodies={BONDIA: load("bondia_sample.xml"), DIARI: load("diari_sample.xml")})
    result = news.latest(limit=2, client=client)
    assert len(result) == 2
    # Newest first: bondia 20:17 then diari 19:00
    assert result[0].title == "Pas endavant però més lluny"
    assert result[1].source == "diari"


def test_latest_query_filter_and_single_source():
    client = FakeClient(bodies={BONDIA: load("bondia_sample.xml")})
    result = news.latest(sources=["bondia"], query="soldeu", client=client)
    assert len(result) == 1 and "Soldeu" in result[0].title


def test_latest_skips_failed_and_unparseable_sources():
    client = FakeClient(bodies={DIARI: b"<<<bad xml"}, raise_for={BONDIA})
    result = news.latest(client=client)
    assert result == []


def test_resolve_unknown_source():
    with pytest.raises(KeyError):
        news.latest(sources=["nope"], client=FakeClient())
