from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import cass
from tests.conftest import FakeClient, load

RSS = "cass_rss.xml"
METGES = "cass_metges.html"


# --------------------------------------------------------------- parse_feed ---
def test_parse_feed_keeps_valid_items_only():
    items = cass.parse_feed(load(RSS))
    # Four valid items; the empty-title, no-title and no-link items are dropped.
    titles = [it["titol"] for it in items]
    assert titles == ["Prestació & acolliment", "Sense data", "Nomes descripcio", "Minim"]


def test_parse_feed_cleans_link_http_and_whitespace():
    first = cass.parse_feed(load(RSS))[0]
    assert first["url"] == "https://www.cass.ad/tramits/acolliment"


def test_parse_feed_summary_and_pubdate():
    first = cass.parse_feed(load(RSS))[0]
    assert first["data"] == "Mon, 06 Jul 2026 13:11:53 +0000"
    assert first["resum"] == "Text del tràmit amb detalls."


def test_parse_feed_datetime_fallback_when_no_pubdate():
    second = cass.parse_feed(load(RSS))[1]
    assert second["data"] == "2026-07-02T15:34:28+02:00"
    assert second["url"] == "https://www.cass.ad/tramits/sense-data"  # already https


def test_parse_feed_description_without_datetime_leaves_date_none():
    third = cass.parse_feed(load(RSS))[2]
    assert third["data"] is None
    assert third["resum"] == "Nomes text"


def test_parse_feed_minimal_item_has_no_date_or_summary():
    fourth = cass.parse_feed(load(RSS))[3]
    assert fourth["data"] is None
    assert fourth["resum"] == ""


def test_parse_feed_empty_payload():
    assert cass.parse_feed(b"") == []


# ------------------------------------------------------------- parse_metges ---
def test_parse_metges_fields():
    rows = cass.parse_metges(load(METGES))
    # Three real providers; the empty-name row and the no-metge row are dropped.
    assert [r["nom"] for r in rows] == ["Moreno Márquez, Joel", "Da Silva, Luís", "Sense Especialitat"]


def test_parse_metges_full_row():
    first = cass.parse_metges(load(METGES))[0]
    assert first == {
        "nom": "Moreno Márquez, Joel",
        "especialitat": "Fisioterapeutes",
        "adreca": "Avda. Esteve Albert, 17",
        "parroquia": "Escaldes-Engordany",
        "telefon": "867 600",
    }


def test_parse_metges_phone_without_colon_and_no_parish():
    taxi = cass.parse_metges(load(METGES))[1]
    assert taxi["telefon"] == "Tel 360 414"
    assert taxi["parroquia"] is None
    assert taxi["adreca"] == ""


def test_parse_metges_missing_specialty_and_parish_only_address():
    row = cass.parse_metges(load(METGES))[2]
    assert row["especialitat"] == ""
    assert row["parroquia"] == "Andorra la Vella"
    assert row["adreca"] == ""
    assert row["telefon"] is None


# ------------------------------------------------------------------ novetats ---
def test_novetats_slices_and_fetches_feed():
    client = FakeClient(body=load(RSS))
    items = cass.novetats(limit=2, client=client)
    assert len(items) == 2
    assert client.urls == [cass.FEED_URL]


# -------------------------------------------------------------------- metges ---
def _page_client():
    page0 = load(METGES)
    return FakeClient(bodies={
        f"{cass.PROVEIDORS_URL}?page=0": page0,
        f"{cass.PROVEIDORS_URL}?page=1": b"<html></html>",
    })


def test_metges_default_single_page():
    rows = cass.metges(client=_page_client())
    assert len(rows) == 3


def test_metges_filter_by_especialitat_accent_insensitive():
    rows = cass.metges(especialitat="fisioterapeutes", client=_page_client())
    assert len(rows) == 1 and rows[0]["nom"].startswith("Moreno")


def test_metges_filter_by_parroquia():
    rows = cass.metges(parroquia="andorra la vella", client=_page_client())
    assert len(rows) == 1 and rows[0]["nom"] == "Sense Especialitat"


def test_metges_filter_by_query_over_name():
    rows = cass.metges(query="silva", client=_page_client())
    assert len(rows) == 1 and rows[0]["nom"] == "Da Silva, Luís"


def test_metges_filter_no_match():
    assert cass.metges(especialitat="oftalmologia", client=_page_client()) == []


def test_metges_limit():
    assert len(cass.metges(limit=1, client=_page_client())) == 1


def test_metges_pages_clamped_to_one_minimum():
    # pages=0 is clamped up to 1 (only page 0 fetched).
    client = _page_client()
    cass.metges(pages=0, client=client)
    assert client.urls == [f"{cass.PROVEIDORS_URL}?page=0"]


def test_metges_stops_on_first_empty_page():
    client = _page_client()
    cass.metges(pages=3, client=client)
    # page 0 has rows, page 1 is empty -> loop breaks, page 2 never fetched.
    assert client.urls == [
        f"{cass.PROVEIDORS_URL}?page=0",
        f"{cass.PROVEIDORS_URL}?page=1",
    ]


# ----------------------------------------------------------------------- hub ---
def test_hub_structure():
    hub = cass.hub()
    assert hub["font"] == cass.BASE
    assert set(hub["seccions"]) == {
        "En línia", "Salut i reemborsaments", "Prestacions", "Autònoms i empreses"
    }
    assert hub["contacte"]["url"].endswith("/contacte")
    # transactional portal present
    online = hub["seccions"]["En línia"]
    assert any(e["url"].endswith("/acces-cass-online") for e in online)


# ----------------------------------------------------------- tools wrappers ---
def test_tool_cass_novetats():
    out = tools.cass_novetats(limit=3, client=FakeClient(body=load(RSS)))
    assert out["count"] == 3 and out["font"] == cass.BASE
    assert len(out["novetats"]) == 3


def test_tool_cass_metges():
    out = tools.cass_metges(especialitat="taxi", client=_page_client())
    assert out["count"] == 1
    assert out["metges"][0]["especialitat"] == "Taxi convencionat"
    assert out["font"] == cass.PROVEIDORS_URL


def test_tool_cass_hub():
    out = tools.cass_hub()
    assert "seccions" in out and out["font"] == cass.BASE
