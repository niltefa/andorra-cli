from __future__ import annotations

from andorra_cli.packs import empresa
from tests.conftest import FakeClient

# A minimal Seu Electrònica search result page (same shape gestions.parse_search reads).
_SEARCH_HTML = b'<a href="/tramits/ca/p/ABC123"><h2>Constituir una societat</h2></a>'


def test_info_steps_in_order_and_resolved_live():
    info = empresa.info(client=FakeClient(body=_SEARCH_HTML))
    assert [p["num"] for p in info["passos"]] == [1, 2, 3, 4, 5, 6, 7]
    # a step with a search term gets its current official tràmit attached, live
    comerc = next(p for p in info["passos"] if "comerç" in p["titol"].lower())
    assert comerc["tramits_oficials"][0]["codi"] == "ABC123"
    assert comerc["tramits_oficials"][0]["url"].startswith("https://www.e-tramits.ad")
    # steps done off the Seu carry no search term and no live lookup
    notari = next(p for p in info["passos"] if "notari" in p["titol"].lower())
    assert notari["cerca"] is None and "tramits_oficials" not in notari
    cass = next(p for p in info["passos"] if p["organisme"] == "CASS")
    assert cass["web"] == "https://www.cass.ad"
    assert {t["sigla"] for t in info["tipus_societat"]} == {"SL", "SA"}


def test_info_survives_catalogue_down():
    # If the Seu can't be reached, the checklist still comes back; tràmits are empty.
    info = empresa.info(client=FakeClient())  # no stub -> every lookup raises, is caught
    comerc = next(p for p in info["passos"] if "comerç" in p["titol"].lower())
    assert comerc["tramits_oficials"] == []
    assert comerc["tramits_oficials_disponible"] is False  # Seu down, not "no procedures"


def test_no_invented_amounts():
    assert "€" not in str(empresa.info(client=FakeClient(body=_SEARCH_HTML)))
