from __future__ import annotations

from andorra_cli.packs import subhastes
from tests.conftest import FakeClient


def test_parse_rows_maps_and_skips():
    rows = [
        {"title": "Subhasta immoble", "url": "http://x/1", "reference": "2026/12", "amount": "150000", "deadline": "2026-12-15", "summary": "Pis a Encamp"},
        {"title": "  ", "url": "http://x/2"},  # no title -> skipped
        {"title": "Vehicle", "amount": "bad"},  # bad amount -> None, url defaults
    ]
    auctions = subhastes.parse_rows(rows)
    assert len(auctions) == 2
    assert auctions[0].amount_eur == 150000.0
    assert auctions[0].reference == "2026/12"
    assert auctions[1].amount_eur is None
    assert auctions[1].url == subhastes.OFFICIAL_URL


def test_auction_to_dict():
    auction = subhastes.parse_rows([{"title": "X"}])[0]
    assert auction.to_dict()["title"] == "X"


class _FakeClient:
    """Returns an openbopa-shaped payload for any URL (no network)."""

    def __init__(self, payload):
        self.payload = payload

    def get_json(self, url, headers=None):
        return self.payload


def test_actives_maps_bopa_documents():
    payload = {
        "total": 3,
        "items": [
            {
                "title": "Edicte de subhasta d'un immoble a Canillo",
                "organism": "Saig",
                "topic": "Subhastes",
                "article_date": "2026-06-17T10:00:00",
                "year": 2026,
                "number": 66,
                "url": "https://www.bopa.ad/Documents/Detall?doc=SAIG_1",
                "highlights": ["... <mark>subhasta</mark> pública ..."],
                "document_id": "SAIG_1",
            },
            {
                "title": "Edicte sense numero",
                "organism": "Saig",
                "topic": "Subhastes",
                "article_date": "2026-05-01T10:00:00",
                "year": 2026,
                "url": "https://www.bopa.ad/Documents/Detall?doc=SAIG_2",
                "highlights": [],
                "document_id": "SAIG_2",
            },
            {
                "title": "Edicte sense enllac",
                "organism": "Saig",
                "topic": "Subhastes",
                "article_date": "2026-04-01T10:00:00",
                "highlights": [],
                "document_id": "SAIG_3",
            },
        ],
        "facets": {},
    }
    result = subhastes.actives(client=_FakeClient(payload))
    assert result["disponible"] is True and result["font_oficial"] == subhastes.OFFICIAL_URL
    rows = result["auctions"]
    assert len(rows) == 3
    assert rows[0].reference == "BOPA 2026/66"
    assert rows[0].url.endswith("SAIG_1")
    assert rows[0].deadline == "2026-06-17"
    assert rows[0].kind == "subhasta judicial"
    assert rows[1].reference is None  # year but no number
    assert rows[2].url == subhastes.OFFICIAL_URL  # no url -> official fallback


def test_classify_kinds():
    assert subhastes.classify("Edicte de subhasta d'un pis") == "subhasta judicial"
    assert subhastes.classify("Concurs nacional públic") == "concurs/licitació"
    assert subhastes.classify("Anunci de licitació") == "concurs/licitació"
    assert subhastes.classify("Un altre edicte qualsevol") is None


def test_actives_only_saig_filters_and_passes_doc_id():
    payload = {
        "total": 1,
        "items": [
            {
                "title": "Edicte de subhasta",
                "organism": "16. Saig",
                "topic": "Subhastes",
                "article_date": "2026-06-17T10:00:00",
                "year": 2026,
                "number": 66,
                "url": "https://www.bopa.ad/Documents/Detall?doc=SAIG_1",
                "highlights": [],
                "document_id": "SAIG_1",
                "id": "2026-66-SAIG_1",
            }
        ],
        "facets": {},
    }
    client = FakeClient(payload=payload)
    rows = subhastes.actives(only_saig=True, client=client)["auctions"]
    assert "organism=" in client.urls[-1]  # the Saig organism filter is sent
    assert rows[0].doc_id == "2026-66-SAIG_1"  # → readable in full via bopa_document


def test_actives_source_down_degrades_gracefully():
    # When the BOPA index is unreachable, actives() reports it instead of crashing.
    client = FakeClient(jsons={"search": "__raise__"})
    result = subhastes.actives(client=client)
    assert result["disponible"] is False and result["auctions"] == []
    assert result["font_oficial"] == subhastes.OFFICIAL_URL


# ----------------------------------------------- tools wrapper degradation ---
from andorra_cli import tools  # noqa: E402


def test_tool_subhastes_actives_source_down():
    out = tools.subhastes_actives(client=FakeClient(jsons={"search": "__raise__"}))
    assert out["disponible"] is False and out["count"] == 0 and out["subhastes"] == []
    assert out["font_oficial"] == subhastes.OFFICIAL_URL and "bopa.ad" in out["nota"]


def test_tool_subhastes_actives_available():
    payload = {"total": 1, "items": [{"title": "Edicte de subhasta", "organism": "16. Saig",
               "article_date": "2026-06-17T10:00:00", "year": 2026, "number": 66,
               "url": "https://www.bopa.ad/x", "highlights": [], "document_id": "S1", "id": "i1"}],
               "facets": {}}
    out = tools.subhastes_actives(client=FakeClient(payload=payload))
    assert out["disponible"] is True and out["count"] == 1
