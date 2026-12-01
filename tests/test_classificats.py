from __future__ import annotations

from andorra_cli.packs import classificats
from tests.conftest import FakeClient

_BUSCO_HTML = (
    # goods card: title + price + parish in slug
    '<a href="https://www.busco.ad/ca/article/609035/joier-andorra-la-vella" kmk="x">'
    '<div class="card"><h2>Joier </h2><div class="price">8 &euro;</div></div></a>'
    # card without price, parish Encamp
    '<a href="https://www.busco.ad/ca/article/1/bicicleta-encamp">'
    "<h2>Bicicleta</h2><p>bon estat</p></a>"
    # card without <h2> -> skipped
    '<a href="https://www.busco.ad/ca/article/2/sense-titol"><div>res</div></a>'
).encode("utf-8")

_FEINA_HTML = (
    '<a href="https://www.buscofeina.ad/ca/treball/609334/cambrer-a-andorra-la-vella">'
    "<h2>Cambrer/a</h2></a>"
).encode("utf-8")

_ROBOTS_OK = b"User-agent: *\nDisallow: /admin\n"
_ROBOTS_BLOCK = b"User-agent: *\nDisallow: /\n"
_BUSCO_ROBOTS = "https://www.busco.ad/robots.txt"
_FEINA_ROBOTS = "https://www.buscofeina.ad/robots.txt"


def test_parse_busco_goods_extracts_and_skips():
    out = classificats.parse_busco(_BUSCO_HTML, segment="article")
    assert len(out) == 2  # third card has no <h2> -> skipped
    a = out[0]
    assert a.title == "Joier" and a.price_eur == 8.0
    assert a.parish == "Andorra la Vella"
    assert a.url.endswith("/joier-andorra-la-vella")
    b = out[1]
    assert b.title == "Bicicleta" and b.price_eur is None and b.parish == "Encamp"
    assert b.to_dict()["price_eur"] is None


def test_parse_busco_jobs():
    out = classificats.parse_busco(_FEINA_HTML, segment="treball")
    assert len(out) == 1
    assert out[0].title == "Cambrer/a" and out[0].parish == "Andorra la Vella"
    assert out[0].price_eur is None


def test_filter_anuncis():
    ads = classificats.parse_busco(_BUSCO_HTML, segment="article")
    # price ceiling drops the price-less one and anything above
    assert [a.title for a in classificats.filter_anuncis(ads, max_price=10)] == ["Joier"]
    # parish filter
    assert [a.title for a in classificats.filter_anuncis(ads, parish="encamp")] == ["Bicicleta"]
    # free text
    assert [a.title for a in classificats.filter_anuncis(ads, query="joier")] == ["Joier"]
    # sorted by price asc, price-less last
    assert [a.title for a in classificats.filter_anuncis(ads)] == ["Joier", "Bicicleta"]


def test_fetch_robots_gate_and_errors():
    # allowed -> parses
    ok = FakeClient(bodies={_BUSCO_ROBOTS: _ROBOTS_OK, classificats.BUSCO.url: _BUSCO_HTML})
    assert len(classificats.segona_ma(client=ok)) == 2
    # disallowed -> []
    blocked = FakeClient(bodies={_BUSCO_ROBOTS: _ROBOTS_BLOCK, classificats.BUSCO.url: _BUSCO_HTML})
    assert classificats.segona_ma(client=blocked) == []
    # allowed but page missing -> fetch raises -> [] (except branch)
    broken = FakeClient(bodies={_BUSCO_ROBOTS: _ROBOTS_OK})
    assert classificats.segona_ma(client=broken) == []


def test_feina_fetches_live():
    ok = FakeClient(bodies={_FEINA_ROBOTS: _ROBOTS_OK, classificats.BUSCOFEINA.url: _FEINA_HTML})
    out = classificats.feina(client=ok)
    assert len(out) == 1 and out[0].title == "Cambrer/a"
