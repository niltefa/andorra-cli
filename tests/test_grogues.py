from __future__ import annotations

import pytest

from andorra_cli.core import http
from andorra_cli.packs import grogues
from tests.conftest import FakeClient


class SeqClient:
    """Returns/raises a scripted sequence across successive get_json calls."""

    def __init__(self, results):
        self.results = list(results)
        self.calls = 0

    def get_json(self, url, **kwargs):
        result = self.results[self.calls]
        self.calls += 1
        if isinstance(result, Exception):
            raise result
        return result


PAYLOAD = {
    "elements": [
        {  # named, classified (office/lawyer), phone + full address + city
            "lat": 42.50,
            "lon": 1.52,
            "tags": {
                "name": "Advocats Forné",
                "office": "lawyer",
                "phone": "+376 800000",
                "addr:street": "Av. Meritxell",
                "addr:housenumber": "10",
                "addr:city": "Andorra la Vella",
            },
        },
        {  # center fallback, website via contact:, street-only address, no city
            "center": {"lat": 42.51, "lon": 1.53},
            "tags": {
                "name": "Fleca Pa",
                "shop": "bakery",
                "contact:website": "https://pa.ad",
                "addr:street": "Carrer Major",
            },
        },
        {  # office=accountant but shop="no" first → skip-"no" branch, contact:phone
            "lat": 42.52,
            "lon": 1.54,
            "tags": {
                "name": "Gestoria Y",
                "shop": "no",
                "office": "accountant",
                "contact:phone": "376111",
            },
        },
        {  # value-selector path: amenity=restaurant (Hostaleria), no contact
            "lat": 42.53,
            "lon": 1.55,
            "tags": {"name": "Can Benet", "amenity": "restaurant"},
        },
        {  # value-selector path: tourism=hotel (Allotjament)
            "lat": 42.54,
            "lon": 1.56,
            "tags": {"name": "Hotel Pic", "tourism": "hotel", "phone": "376222"},
        },
        {  # craft with unknown value → prettify fallback, no contact
            "lat": 42.57,
            "lon": 1.59,
            "tags": {"name": "Taller X", "craft": "glazier"},
        },
        {  # named but no business signal at all → skipped
            "lat": 42.55,
            "lon": 1.57,
            "tags": {"name": "Res", "amenity": "bench"},
        },
        {  # business but no name → skipped
            "lat": 42.56,
            "lon": 1.58,
            "tags": {"shop": "bakery"},
        },
    ]
}


def test_official_is_link_only_no_taxonomy():
    # We must NOT ship Andorra Telecom's category taxonomy; only a link to their site.
    assert grogues.OFICIAL_BASE == "https://www.paginesgrogues.ad"
    assert not hasattr(grogues, "OFICIAL_SLUGS")
    assert not hasattr(grogues, "OSM_TO_OFICIAL")


def test_build_query_covers_keys_and_values():
    q = grogues.build_query(limit=55)
    for key, _ in grogues.BUSINESS_KEYS:
        assert f'nwr["{key}"]["name"]' in q
    assert 'nwr["amenity"="restaurant"]["name"]' in q
    assert 'nwr["tourism"="hotel"]["name"]' in q
    assert "42.42" in q and "1.79" in q
    assert "out tags center 55;" in q


def test_prettify():
    assert grogues._prettify("estate_agent") == "Estate agent"


def test_classify_key_and_value_paths():
    assert grogues._classify({"shop": "hairdresser"}) == ("Comerç", "Perruqueria")
    # shop="no" is skipped, falls through to office
    assert grogues._classify({"shop": "no", "office": "accountant"}) == (
        "Oficines i serveis",
        "Gestoria",
    )
    # unknown value → prettified fallback
    assert grogues._classify({"craft": "glazier"}) == ("Oficis i artesania", "Glazier")
    # value-selector path (not a BUSINESS_KEYS key)
    assert grogues._classify({"amenity": "restaurant"}) == ("Hostaleria", "Restaurant")
    assert grogues._classify({"tourism": "hotel"}) == ("Allotjament", "Hotel")
    # neither a business key nor a curated value
    assert grogues._classify({"amenity": "bench"}) is None


def test_address_variants():
    assert grogues._address({"addr:street": "Av. Meritxell", "addr:housenumber": "10"}) == (
        "Av. Meritxell 10"
    )
    assert grogues._address({"addr:street": "Carrer Major"}) == "Carrer Major"
    assert grogues._address({}) is None


def test_parse_classifies_sorts_and_skips():
    rows = grogues.parse(PAYLOAD)
    names = [r["nom"] for r in rows]
    assert "Res" not in names  # no business signal
    assert len(rows) == 6
    # contact-first (phone OR website), then alphabetical within each bucket
    assert names == [
        "Advocats Forné",  # contact, "a"
        "Fleca Pa",        # contact (website), "f"
        "Gestoria Y",      # contact, "g"
        "Hotel Pic",       # contact, "h"
        "Can Benet",       # no contact, "c"
        "Taller X",        # no contact, "t"
    ]
    forne = rows[0]
    assert forne["grup"] == "Oficines i serveis"
    assert forne["categoria"] == "Advocat"
    assert forne["adreca"] == "Av. Meritxell 10"
    assert forne["parroquia"] == "Andorra la Vella"
    assert "oficial" not in forne  # no per-business reproduction of their data
    # center fallback + contact:website
    fleca = next(r for r in rows if r["nom"] == "Fleca Pa")
    assert (fleca["lat"], fleca["lon"]) == (42.51, 1.53)
    assert fleca["web"] == "https://pa.ad"
    assert fleca["parroquia"] is None
    hotel = next(r for r in rows if r["nom"] == "Hotel Pic")
    assert hotel["grup"] == "Allotjament" and hotel["categoria"] == "Hotel"


def test_directori_basic_and_limit():
    rows = grogues.directori(client=FakeClient(payload=PAYLOAD))
    assert rows[0]["nom"] == "Advocats Forné"
    assert len(grogues.directori(client=FakeClient(payload=PAYLOAD), limit=1)) == 1


def test_directori_query_filter_matches_name_or_category():
    rows = grogues.directori(client=FakeClient(payload=PAYLOAD), query="restaurant")
    assert [r["nom"] for r in rows] == ["Can Benet"]
    rows = grogues.directori(client=FakeClient(payload=PAYLOAD), query="fleca")
    assert [r["nom"] for r in rows] == ["Fleca Pa"]


def test_directori_categoria_filter_matches_group_or_subcategory():
    rows = grogues.directori(client=FakeClient(payload=PAYLOAD), categoria="allotjament")
    assert [r["nom"] for r in rows] == ["Hotel Pic"]
    rows = grogues.directori(client=FakeClient(payload=PAYLOAD), categoria="advocat")
    assert [r["nom"] for r in rows] == ["Advocats Forné"]


def test_directori_parish_filter_skips_missing():
    rows = grogues.directori(client=FakeClient(payload=PAYLOAD), parish="andorra")
    assert [r["nom"] for r in rows] == ["Advocats Forné"]


def test_directori_falls_back_to_next_endpoint():
    client = SeqClient([http.HttpError("first down"), PAYLOAD])
    rows = grogues.directori(client=client, endpoints=("a", "b"))
    assert client.calls == 2
    assert rows[0]["nom"] == "Advocats Forné"


def test_directori_all_endpoints_fail_raises_last_error():
    client = SeqClient([http.HttpError("a"), http.HttpError("b")])
    with pytest.raises(http.HttpError):
        grogues.directori(client=client, endpoints=("a", "b"))


def test_directori_no_endpoints_raises():
    with pytest.raises(http.HttpError):
        grogues.directori(client=FakeClient(payload=PAYLOAD), endpoints=())


# --- Official on-demand lookup (single category page) ---

OFICIAL_HTML = """
<div class="ordenar-resultats"></div><a>114 resultats</a>
<div class="resultats">
  <div class="resultat-nom-web commercial-name"><a href="/abc"><h3>ABC ADVOCATS &amp; FILLS</h3></a></div>
  <div class="url">abc</div>
  <div class="phone-number" style="display:none;">805060 </div>
  <div class="main-address"> Av. Meritxell 10 Andorra la Vella Andorra AD500 </div>
  <div class="location">42.5084,1.5359</div>
  <div class="resultat-nom-web commercial-name"><a href="/x"><h3>BUFET SENSE DADES</h3></a></div>
</div>
""".encode("utf-8")


def test_slugify():
    assert grogues._slugify("Metges · Cardiologia") == "metges-cardiologia"
    assert grogues._slugify("Òptiques!!") == "optiques"
    assert grogues._slugify("  ---  ") == ""


def test_clean_entities():
    assert grogues._clean("  A &amp;  B  ") == "A & B"
    assert grogues._clean("Josep&#39;s") == "Josep's"


def test_parish_match_and_none():
    assert grogues._parish("Av. x, Encamp Andorra") == "Encamp"
    assert grogues._parish("Carrer sense parroquia") is None
    assert grogues._parish(None) is None


def test_oficial_consulta_url():
    assert grogues.oficial_consulta_url("Advocats") == grogues.OFICIAL_BASE + "/categoria/advocats"


def test_total_resultats_present_and_absent():
    assert grogues.total_resultats("<a>1.114 resultats</a>") == 1114
    assert grogues.total_resultats("<a>cap coincidència</a>") is None


def test_parse_listings_full_and_minimal():
    rows = grogues.parse_listings(OFICIAL_HTML.decode())
    assert len(rows) == 2
    abc = rows[0]
    assert abc["nom"] == "ABC ADVOCATS & FILLS"
    assert abc["telefon"] == "805060"
    assert abc["parroquia"] == "Andorra la Vella"
    assert (round(abc["lat"], 4), round(abc["lon"], 4)) == (42.5084, 1.5359)
    assert abc["fitxa"] == grogues.OFICIAL_BASE + "/abc"
    # minimal entry: name only, everything else None
    bufet = rows[1]
    assert bufet["nom"] == "BUFET SENSE DADES"
    assert bufet["telefon"] is None and bufet["adreca"] is None
    assert bufet["lat"] is None and bufet["parroquia"] is None and bufet["fitxa"] is None


def test_parse_listings_skips_marker_without_name():
    # a chunk carrying the marker but no <h3> name is skipped
    assert grogues.parse_listings("resultat-nom-web commercial-name <div>no name</div>") == []


def test_consulta_parses_and_attributes():
    r = grogues.consulta("Advocats", client=FakeClient(body=OFICIAL_HTML))
    assert r["categoria"] == "advocats"
    assert r["url"].endswith("/categoria/advocats")
    assert r["total_oficial"] == 114
    assert [b["nom"] for b in r["resultats"]] == ["ABC ADVOCATS & FILLS", "BUFET SENSE DADES"]
    assert "Andorra Telecom" in r["drets"]


def test_consulta_parish_filter_and_limit():
    r = grogues.consulta("advocats", parish="Andorra la Vella", client=FakeClient(body=OFICIAL_HTML))
    assert [b["nom"] for b in r["resultats"]] == ["ABC ADVOCATS & FILLS"]
    r2 = grogues.consulta("advocats", limit=1, client=FakeClient(body=OFICIAL_HTML))
    assert len(r2["resultats"]) == 1
