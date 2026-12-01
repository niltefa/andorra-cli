from __future__ import annotations

from andorra_cli import docs
from andorra_cli.docs import Document, DocStore


def test_document_markdown():
    d = Document(
        id="x",
        title="T",
        sections=[{"id": "s1", "heading": "H", "markdown": "body"}, {"id": "s2", "heading": "", "markdown": "plain"}],
    )
    md = d.markdown()
    assert md.startswith("# T") and "## H" in md and "body" in md and "plain" in md


def test_markdown_edges():
    assert Document(id="x", title="Only", sections=[]).markdown() == "# Only"
    empty = Document(id="y", title="T", sections=[{"id": "s", "heading": "", "markdown": ""}])
    assert empty.markdown() == "# T"  # the empty section is filtered out


def test_store_crud(tmp_path):
    store = DocStore(str(tmp_path), clock=lambda: 100.0)
    doc = store.create("Report")
    assert doc.id and doc.title == "Report" and doc.created == 100.0
    assert store.get(doc.id).title == "Report"
    assert store.get("missing") is None

    added = store.add_section(doc.id, "Intro", "hello")
    sid = added.sections[0]["id"]
    assert len(added.sections) == 1
    assert store.add_section("missing", "x", "y") is None

    updated = store.update_section(doc.id, sid, markdown="updated", heading="New")
    assert updated.sections[0]["markdown"] == "updated" and updated.sections[0]["heading"] == "New"
    # update only the heading (markdown stays) and only the markdown (heading stays)
    assert store.update_section(doc.id, sid, heading="OnlyHead").sections[0]["heading"] == "OnlyHead"
    assert store.update_section(doc.id, sid, markdown="OnlyBody").sections[0]["markdown"] == "OnlyBody"
    assert store.update_section(doc.id, "nope") is None
    assert store.update_section("missing", sid) is None

    assert store.set_title(doc.id, "Nou títol").title == "Nou títol"
    assert store.set_title("missing", "x") is None


def test_store_corrupt_file_returns_none(tmp_path):
    (tmp_path / "bad.json").write_text("not json", encoding="utf-8")
    assert DocStore(str(tmp_path)).get("bad") is None


def test_url_raw_and_render():
    d = Document(id="abc", title="Títol", sections=[{"id": "s", "heading": "H", "markdown": "x"}], updated=5.0)
    assert docs.url_for("abc").endswith("/d/abc")
    raw = docs.raw_payload(d)
    assert raw["title"] == "Títol" and "## H" in raw["markdown"] and raw["updated"] == 5.0
    page = docs.render_page(d)
    assert "<title>Títol</title>" in page and 'DOC_ID="abc"' in page and '"Títol"' in page
