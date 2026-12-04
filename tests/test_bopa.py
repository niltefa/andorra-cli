from __future__ import annotations

from andorra_cli.packs import bopa
from tests.conftest import FakeClient

PAYLOAD = {
    "total": 3881,
    "items": [
        {
            "document_id": "CGP_123",
            "title": "Edicte del <em>pressupost</em>",
            "organism": "03. Govern",
            "topic": "Ordinacions",
            "year": 2026,
            "number": 112,
            "article_date": "2026-09-22T10:00:00+00:00",
            "url": "https://www.bopa.ad/Documents/Detall?doc=CGP_123",
            "highlights": ["...del <em>pressupost</em> general..."],
        },
        {
            "document_id": "X2",
            "title": "Sense highlights",
            "year": 2025,
            "number": 5,
            "published_at": "2025-01-02T00:00:00+00:00",
            "url": "u",
            "highlights": [],
        },
    ],
    "facets": {
        "organisms": [{"key": "03. Govern", "doc_count": 1557}],
        "topics": [{"key": "Ordinacions", "doc_count": 622}],
        "years": [{"key": 2026, "doc_count": 341}],
    },
}


def test_parse_results():
    out = bopa.parse_results(PAYLOAD)
    assert out["total"] == 3881 and len(out["documents"]) == 2
    first = out["documents"][0]
    assert first["title"] == "Edicte del pressupost"  # tags stripped
    assert first["snippet"] == "...del pressupost general..." and first["date"] == "2026-09-22"
    assert out["documents"][1]["date"] == "2025-01-02" and out["documents"][1]["snippet"] == ""
    assert out["facets"]["organisms"][0]["key"] == "03. Govern"


def test_search_builds_params_and_parses():
    client = FakeClient(payload=PAYLOAD)
    out = bopa.search("pressupost", year=2026, organism="03. Govern", topic="Ordinacions", client=client)
    assert out["total"] == 3881
    # the request URL carries every filter
    url = client.urls[-1]
    assert "q=pressupost" in url and "year=2026" in url and "organism=" in url and "topic=" in url


def test_latest_without_query():
    out = bopa.latest(size=5, client=FakeClient(payload=PAYLOAD))
    assert out["total"] == 3881 and len(out["documents"]) == 2


DOC_PAYLOAD = {
    "document": {
        "id": "2026-111-CSC_2026_09_24_10_00_46",
        "title": "Edicte del <em>concurs</em>",
        "organism": "16. Saig",
        "topic": "Subhastes",
        "article_date": "2026-09-22T10:00:00+00:00",
        "year": 2026,
        "number": 111,
        "url": "https://www.bopa.ad/Documents/Detall?doc=CSC_2026_09_24_10_00_46",
        "text": "Text complet de l'edicte de subhasta.",
    },
    "assets": [
        {"id": "a", "url": "https://blob/x.pdf", "mime": "application/pdf", "pages": 2},
    ],
}


def test_parse_document_full():
    out = bopa.parse_document(DOC_PAYLOAD)
    assert out["doc_id"] == "CSC_2026_09_24_10_00_46"
    assert out["text"].startswith("Text complet")
    assert out["pdf_url"] == "https://blob/x.pdf" and out["pages"] == 2
    assert out["title"] == "Edicte del concurs"  # tags stripped
    assert out["date"] == "2026-09-22" and out["organism"] == "16. Saig"


def test_parse_document_non_pdf_and_missing_assets():
    # a non-pdf asset is ignored
    p = {"document": {"id": "", "text": "x"}, "assets": [{"mime": "image/png", "url": "i"}]}
    out = bopa.parse_document(p)
    assert out["pdf_url"] == "" and out["pages"] is None and out["doc_id"] == ""
    # no assets at all → loop body never runs; text defaults to ""
    out2 = bopa.parse_document({"document": {"id": "a-b-c"}})
    assert out2["pdf_url"] == "" and out2["doc_id"] == "c" and out2["text"] == ""


def test_document_fetches_and_parses():
    out = bopa.document("2026-111-CSC_2026_09_24_10_00_46", client=FakeClient(payload=DOC_PAYLOAD))
    assert out["text"].startswith("Text complet") and out["pages"] == 2


def test_document_empty_id_returns_none():
    assert bopa.document("  ", client=FakeClient(payload=DOC_PAYLOAD)) is None


def test_document_http_error_returns_none():
    assert bopa.document("x-y-z", client=FakeClient(jsons={"documents": "__raise__"})) is None


def test_document_not_found_returns_none():
    assert bopa.document("x-y-z", client=FakeClient(payload={})) is None


# ------------------------------------------- graceful degradation (source down) ---
def test_search_success_marks_disponible():
    out = bopa.search("pressupost", client=FakeClient(payload=PAYLOAD))
    assert out["disponible"] is True and out["total"] == 3881


def test_search_source_down_returns_unavailable():
    out = bopa.search("x", client=FakeClient(jsons={"search": "__raise__"}))
    assert out["disponible"] is False
    assert out["total"] == 0 and out["documents"] == []
    assert out["facets"]["organisms"] == [] and out["facets"]["years"] == []
    assert out["font_oficial"] == bopa.OFICIAL_URL and "bopa.ad" in out["nota"]


def test_search_source_down_links_the_same_search_on_bopa_ad():
    out = bopa.search("llei del joc", client=FakeClient(jsons={"search": "__raise__"}))
    assert out["disponible"] is False and out["documents"] == []
    assert out["cerca_oficial"] == "https://www.bopa.ad/Documents?search=llei%20del%20joc"
    assert out["font_oficial"] == bopa.OFICIAL_URL and "bopa.ad" in out["nota"]


def test_cerca_oficial_url_escapes_the_query():
    assert bopa.cerca_oficial_url("IGI & IRPF") == "https://www.bopa.ad/Documents?search=IGI%20%26%20IRPF"


def test_latest_inherits_graceful_degradation():
    out = bopa.latest(client=FakeClient(jsons={"search": "__raise__"}))
    assert out["disponible"] is False and out["font_oficial"] == bopa.OFICIAL_URL
    assert "cerca_oficial" not in out  # no query, so no search to link
