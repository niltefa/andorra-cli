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



PERIODIC = news.SOURCES["periodic"].url
VEULLIURE = news.SOURCES["veulliure"].url


def test_parse_periodic_wordpress_feed():
    [article] = news.parse_feed(load("periodic_sample.xml"), news.SOURCES["periodic"])
    assert article.title == "El sindicat assegura que s’han sentit «coaccionats» per Govern"
    assert article.url == "https://elperiodic.ad/habitatge/el-sindicat-assegura-coaccionats/"
    assert article.source_name == "El Periòdic d'Andorra"
    assert article.category == "Habitatge"  # first of several WordPress categories
    # The HTML in the description is reduced to plain text.
    assert article.summary == (
        "Subtítol: Les promotores confien a aplegar prop de 3.000 persones "
        "Una concentració a la plaça del Solà […]"
    )
    assert article.published_ts is not None


def test_parse_veulliure_drops_teaser_summary():
    first, second = news.parse_feed(load("veulliure_sample.xml"), news.SOURCES["veulliure"])
    assert first.title == "El web d’Andorra Unió Europea presenta problemes d’accés"
    assert first.url == "https://laveulliure.ad/ca/article/el-web-dandorra-unio-europea-presenta-problemes-dacces"
    assert first.source_name == "La Veu Lliure"
    # The Drupal teaser only repeats title, author and date: not a summary.
    assert first.summary == "" and second.summary == ""
    assert first.category is None
    assert first.published_ts > second.published_ts


def test_latest_merges_new_sources():
    client = FakeClient(bodies={PERIODIC: load("periodic_sample.xml"), VEULLIURE: load("veulliure_sample.xml")})
    result = news.latest(sources=["periodic", "veulliure"], client=client)
    assert [a.source for a in result] == ["periodic", "veulliure", "veulliure"]


def test_new_sources_are_allowlisted():
    from urllib.parse import urlparse

    from andorra_cli.core import config

    for key in ("periodic", "veulliure"):
        assert config.host_allowed(urlparse(news.SOURCES[key].url).hostname)


def test_latest_collects_unreachable_source_keys():
    # When `errors` is given, the keys of UNREACHABLE feeds are recorded so a
    # caller can tell "every feed is down" apart from "no recent news".
    client = FakeClient(bodies={DIARI: load("diari_sample.xml")}, raise_for={BONDIA})
    errors: list[str] = []
    news.latest(sources=["bondia", "diari"], client=client, errors=errors)
    assert errors == ["bondia"]
