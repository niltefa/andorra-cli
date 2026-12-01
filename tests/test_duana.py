from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import duana


def test_info_structure_and_counts():
    info = duana.info()
    assert len(info["franquicies"]) == 5
    assert len(info["fonts"]) == 3
    assert len(info["direccions"]) == 2
    assert info["font_oficial"] == duana.FONT_OFICIAL
    assert info["font_oficial"].startswith("https://www.govern.ad/")


def test_info_every_franquicia_is_orientative():
    for f in duana.info()["franquicies"]:
        assert f["categoria"] and f["orientatiu"]


def test_info_nota_flags_orientative_and_no_invention():
    nota = duana.info()["nota"]
    assert "ORIENTATIUS" in nota
    assert "inventen" in nota.lower()


def test_info_returns_copies_not_the_constants():
    info = duana.info()
    info["franquicies"][0]["categoria"] = "mutat"
    assert duana.FRANQUICIES[0]["categoria"] != "mutat"


def test_tool_duana_andorra():
    out = tools.duana_andorra()
    assert set(out) >= {"franquicies", "direccions", "fonts", "font_oficial", "nota"}
