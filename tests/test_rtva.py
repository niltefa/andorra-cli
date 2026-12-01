from __future__ import annotations

import pytest

from andorra_cli import tools
from andorra_cli.packs import rtva
from tests.conftest import FakeClient, load

FRONT = "https://www.rtva.ad/ca/noticies"


def test_parse_articles_fields_url_and_category():
    articles = rtva.parse_articles(load("rtva_noticies.html"))
    # Five real articles survive: ids 1, 2, 7, 8, 9 (channel, empty title,
    # empty slug and the duplicate id are all dropped).
    assert [a.title for a in articles] == [
        "Titol A",
        "Titol B",
        "Portada general",
        "Entrada de blog",
        "Arrel",
    ]
    first = articles[0]
    assert first.url == "https://www.rtva.ad/ca/noticies/politica/titol-a"
    assert first.category == "politica"
    assert first.source == "rtva" and first.source_name == "RTVA (Andorra Difusió)"
    assert first.summary == "resum A"
    assert first.published is None and first.published_ts is None
    # A slug without a leading slash still yields an absolute /ca URL.
    assert articles[1].url == "https://www.rtva.ad/ca/esports/neu/titol-b"
    assert articles[1].category == "esports"
    # Section inferred from the first segment when it is not "noticies".
    assert articles[3].category == "blog"
    # "/noticies" (no section) and "/" (root) carry no category.
    assert articles[2].category is None
    assert articles[4].category is None
    assert articles[4].url == "https://www.rtva.ad/ca/"


def test_parse_articles_no_next_data():
    assert rtva.parse_articles(b"<html><body>no script here</body></html>") == []


def test_parse_articles_invalid_json():
    html = b'<script id="__NEXT_DATA__" type="application/json">{not json}</script>'
    assert rtva.parse_articles(html) == []


def test_parse_articles_missing_page():
    html = (
        b'<script id="__NEXT_DATA__" type="application/json">'
        b'{"props":{"pageProps":{}}}</script>'
    )
    assert rtva.parse_articles(html) == []


def test_resolve_category_variants():
    assert rtva.resolve_category(None) is None
    assert rtva.resolve_category("totes") is None
    assert rtva.resolve_category("") is None
    assert rtva.resolve_category("notícies") is None
    assert rtva.resolve_category("esport") == "esports"  # alias
    assert rtva.resolve_category("Politica") == "politica"
    with pytest.raises(KeyError):
        rtva.resolve_category("pistes-de-neu")


def test_section_url():
    assert rtva.section_url(None) == FRONT
    assert rtva.section_url("esports") == "https://www.rtva.ad/ca/esports"
    assert rtva.section_url("cultura") == "https://www.rtva.ad/ca/noticies/cultura"


def test_noticies_default_fetches_front_page():
    client = FakeClient(bodies={FRONT: load("rtva_noticies.html")})
    out = rtva.noticies(client=client)
    assert len(out) == 5
    assert client.urls == [FRONT]


def test_noticies_limit_and_category_url():
    url = "https://www.rtva.ad/ca/noticies/politica"
    client = FakeClient(bodies={url: load("rtva_noticies.html")})
    out = rtva.noticies(categoria="politica", limit=2, client=client)
    assert len(out) == 2
    assert client.urls == [url]


def test_noticies_query_filters():
    client = FakeClient(bodies={FRONT: load("rtva_noticies.html")})
    out = rtva.noticies(query="titol", client=client)
    assert [a.title for a in out] == ["Titol A", "Titol B"]


_PROG_HTML = (
    '<script id="__NEXT_DATA__" type="application/json">'
    '{"props":{"pageProps":{"page":{"body":['
    '{"type":"channel_video","start_date_time":"2026-11-28 15:00:00 +0000 UTC","title":"Andorra Televisió"},'
    '{"show_schedule_id":1,"start_date_time":"2026-11-28 13:00:00 +0000 UTC","end_date_time":"2026-11-28 15:00:00 +0000 UTC","title":"Futbol. UD Las Palmas - FC Andorra","subtitle":"Segona Divisió","content_slug":"/programes/esports/futbol"},'
    '{"show_schedule_id":2,"start_date_time":"2026-11-28 16:00:00 +0000 UTC","end_date_time":"2026-11-28 16:30:00 +0000 UTC","title":"Informatiu Migdia","subtitle":"","content_slug":""},'
    '{"show_schedule_id":3,"start_date_time":"data dolenta","title":"Programa sense hora"},'
    '{"show_schedule_id":1,"start_date_time":"2026-11-28 13:00:00 +0000 UTC","title":"Futbol. UD Las Palmas - FC Andorra"}'
    ']}}}}</script>'
).encode("utf-8")


def test_parse_programacio_full_grid():
    progs = rtva.parse_programacio(_PROG_HTML)
    # channel tile excluded, duplicate collapsed -> 3 real entries
    assert len(progs) == 3
    futbol = next(p for p in progs if p["esport"])
    assert futbol["titol"].startswith("Futbol. UD Las Palmas")
    assert futbol["inici"] == "2026-11-28 14:00"  # 13:00 UTC -> Andorra local
    assert futbol["fi"] == "16:00" and futbol["subtitol"] == "Segona Divisió"
    assert futbol["url"].endswith("/ca/programes/esports/futbol")
    # a non-sports show, and the bad-date one with inici None
    informatiu = next(p for p in progs if p["titol"] == "Informatiu Migdia")
    assert informatiu["esport"] is False and informatiu["url"] is None
    assert any(p["inici"] is None for p in progs)


def test_parse_programacio_only_sports():
    progs = rtva.parse_programacio(_PROG_HTML, nomes_esports=True)
    assert len(progs) == 1 and progs[0]["esport"] is True


def test_parse_programacio_bad_payloads():
    assert rtva.parse_programacio(b"<html>no next data</html>") == []
    assert rtva.parse_programacio(
        b'<script id="__NEXT_DATA__" type="application/json">{bad</script>'
    ) == []
    assert rtva.parse_programacio(
        b'<script id="__NEXT_DATA__" type="application/json">{"props":{"pageProps":{}}}</script>'
    ) == []


def test_programacio_fetches_and_limits():
    client = FakeClient(bodies={rtva.PROGRAMACIO_URL: _PROG_HTML})
    assert len(rtva.programacio(limit=2, client=client)) == 2
    assert client.urls == [rtva.PROGRAMACIO_URL]


def test_rtva_programacio_tool():
    out = tools.rtva_programacio(nomes_esports=True, client=FakeClient(bodies={rtva.PROGRAMACIO_URL: _PROG_HTML}))
    assert out["nomes_esports"] is True and out["count"] == 1
    assert out["programacio"][0]["esport"] is True


def test_rtva_noticies_tool_returns_dicts():
    client = FakeClient(bodies={FRONT: load("rtva_noticies.html")})
    out = tools.rtva_noticies(client=client)
    assert isinstance(out, list) and out[0]["source"] == "rtva"
    assert "published_ts" not in out[0]  # dropped by Article.to_dict
