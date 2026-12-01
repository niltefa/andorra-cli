from __future__ import annotations

from andorra_cli.packs import housing
from andorra_cli.packs.housing import Listing, filter_listings
from tests.conftest import FakeClient

_BUSCOCASA_HTML = (
    # card 1: rent, Escaldes, price + m2 + hab + agency logo
    '<li><a href="https://www.buscocasa.ad/ca/immoble/609236/pis-en-lloguer-al-centre">'
    '<div class="uk-float-right" style="font-weight:600;">2.300 &euro;</div>'
    '<img src="x" alt="Ferrutx Immobles" />'
    '<div class="box-titol"><h2>Pis en lloguer al centre d’Escaldes </h2></div>'
    "<p><em>Lloguer 90 m2 - 3 hab. </em><br>Pis maco</p></a></li>"
    # card 2: sale (from URL slug), Encamp, no agency <img> -> default agency
    '<li><a href="https://www.buscocasa.ad/ca/immoble/609232/pis-en-venda-a-encamp">'
    '<div class="uk-float-right">1.500.000 &euro;</div>'
    "<div class=\"box-titol\"><h2>Pis a Encamp</h2></div>"
    "<p><em>120 m2 - 4 hab.</em></p></a></li>"
    # card 3: no <h2> title -> skipped entirely
    '<li><a href="https://www.buscocasa.ad/ca/immoble/1/sense-titol"><div>res</div></a></li>'
    # card 4: no price, empty alt, no m2/hab, no parish in title
    '<li><a href="https://www.buscocasa.ad/ca/immoble/2/estudi">'
    '<img alt="" /><h2>Estudi lluminós</h2><p>A consultar</p></a></li>'
).encode("utf-8")


def test_parse_buscocasa_extracts_and_skips():
    out = housing.parse_buscocasa(_BUSCOCASA_HTML)
    assert [x.url.rsplit("/", 2)[-2] for x in out] == ["609236", "609232", "2"]  # card 3 skipped
    first = out[0]
    assert first.operation == "rent" and first.price_eur == 2300.0
    assert first.rooms == 3 and first.area_m2 == 90.0 and first.parish == "Escaldes"
    assert first.agency == "Ferrutx Immobles"
    second = out[1]
    assert second.operation == "sale"  # inferred from the URL slug
    assert second.price_eur == 1500000.0 and second.parish == "Encamp"
    assert second.agency == "BuscoCasa"  # no agency <img> -> default
    third = out[2]
    assert third.price_eur is None and third.rooms is None and third.area_m2 is None
    assert third.parish is None and third.agency == "BuscoCasa"  # empty alt -> default


def test_buscocasa_fetches_live():
    out = housing.buscocasa(client=FakeClient(body=_BUSCOCASA_HTML))
    assert len(out) == 3 and out[0].agency == "Ferrutx Immobles"

LISTINGS = [
    Listing(title="Pis 2 hab Encamp", url="u1", agency="a", operation="rent", price_eur=1100, rooms=2, parish="Encamp"),
    Listing(title="Àtic de luxe", url="u2", agency="a", operation="sale", price_eur=500000, rooms=4, parish="Escaldes-Engordany"),
    Listing(title="Estudi sense preu", url="u3", agency="a", operation="rent", price_eur=None, rooms=1, parish="Encamp"),
    Listing(title="Pis 3 hab", url="u4", agency="a", operation="rent", price_eur=1400, rooms=3, parish="Andorra la Vella"),
]


def test_filter_by_operation_and_price():
    out = filter_listings(LISTINGS, operation="rent", max_price=1200)
    assert [x.url for x in out] == ["u1"]  # None price excluded, 1400 excluded


def test_filter_by_rooms_parish_query_and_sort():
    out = filter_listings(LISTINGS, min_rooms=2)
    # rooms>=2 drops the studio (u3); sorted by price ascending
    assert [x.url for x in out] == ["u1", "u4", "u2"]

    # parish filter keeps the price-less studio; it sorts last (inf)
    assert [x.url for x in filter_listings(LISTINGS, parish="encamp")] == ["u1", "u3"]
    assert [x.url for x in filter_listings(LISTINGS, query="àtic")] == ["u2"]


def test_listing_to_dict():
    assert LISTINGS[0].to_dict()["operation"] == "rent"


# --- Nou Aire adapter -------------------------------------------------------

_NOUAIRE_HTML = (
    # card A: sale (comprar), all fields present
    '<div class="card">'
    '<a href="/ca/ref31467_comprar-apartamento-escaldes-engordany-3habitaciones-2banos-105metros.html" class="no-underline">'
    '<div class="slider-img"></div></a>'
    '<div class="card-info"><h4 class="m0">Apartamento</h4>'
    '<p class="card-location">Escaldes-Engordany</p>'
    '<p class="card-description">Confort i ubicació</p>'
    '<div class="pull-right"><span class="price">595.000 €</span></div></div></div>'
    # card B: rent (alquilar), minimal slug, no h4/location/price/rooms/area
    '<div class="card">'
    '<a href="/ca/ref00387_alquilar-terreno-industrial.html"></a>'
    '<div class="card-info"><p class="card-description">Sòl industrial</p></div></div>'
    # card C: no property href -> skipped
    '<div class="card"><div class="card-info">sense enllaç</div></div>'
).encode("utf-8")


def test_parse_nouaire_extracts_and_skips():
    out = housing.parse_nouaire(_NOUAIRE_HTML)
    assert len(out) == 2  # third card has no ref URL -> skipped
    a = out[0]
    assert a.url == (
        "https://www.nouaire.com/ca/ref31467_comprar-apartamento-"
        "escaldes-engordany-3habitaciones-2banos-105metros.html"
    )
    assert a.operation == "sale" and a.price_eur == 595000.0
    assert a.rooms == 3 and a.area_m2 == 105.0 and a.parish == "Escaldes"
    assert a.title == "Apartamento · Escaldes-Engordany"
    b = out[1]
    assert b.operation == "rent"  # "alquilar" in the slug
    assert b.price_eur is None and b.rooms is None and b.area_m2 is None
    assert b.parish is None and b.title  # title falls back to the slug text


def test_nouaire_fetches_live():
    out = housing.nouaire(client=FakeClient(body=_NOUAIRE_HTML))
    assert len(out) == 2 and out[0].agency == "Nou Aire"


# --- robots.txt gate + aggregation -----------------------------------------

_ROBOTS_OK = b"User-agent: *\nDisallow: /admin/\n"
_ROBOTS_BLOCK = b"User-agent: *\nDisallow: /\n"
_BC_ROBOTS = "https://www.buscocasa.ad/robots.txt"
_NOU_ROBOTS = "https://www.nouaire.com/robots.txt"


def test_robots_allows_variants():
    url = housing.NOUAIRE.url
    assert housing.robots_allows(url, client=FakeClient(bodies={_NOU_ROBOTS: _ROBOTS_OK})) is True
    assert housing.robots_allows(url, client=FakeClient(bodies={_NOU_ROBOTS: _ROBOTS_BLOCK})) is False
    # robots.txt unreachable -> allowed by convention (fail-open)
    assert housing.robots_allows(url, client=FakeClient(raise_for={_NOU_ROBOTS})) is True


def test_all_listings_skips_portal_disallowed_by_robots():
    client = FakeClient(bodies={
        _BC_ROBOTS: _ROBOTS_OK, housing.BUSCOCASA.url: _BUSCOCASA_HTML,
        _NOU_ROBOTS: _ROBOTS_BLOCK, housing.NOUAIRE.url: _NOUAIRE_HTML,
    })
    listings, covered, skipped = housing.all_listings(client=client)
    assert covered == ["BuscoCasa"] and skipped == ["Nou Aire"]
    assert all(x.agency != "Nou Aire" for x in listings)


def test_all_listings_skips_portal_on_fetch_error():
    # Both robots allow, but Nou Aire's page body is missing -> fetch raises -> skipped.
    client = FakeClient(bodies={
        _BC_ROBOTS: _ROBOTS_OK, housing.BUSCOCASA.url: _BUSCOCASA_HTML,
        _NOU_ROBOTS: _ROBOTS_OK,
    })
    listings, covered, skipped = housing.all_listings(client=client)
    assert covered == ["BuscoCasa"] and skipped == ["Nou Aire"]
    assert listings and all(x.agency != "Nou Aire" for x in listings)
