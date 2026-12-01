from __future__ import annotations

from andorra_cli.packs import educacio


def test_info_three_systems_and_links():
    info = educacio.info()
    assert len(info["sistemes"]) == 3
    noms = [s["sistema"] for s in info["sistemes"]]
    assert any("andorr" in n.lower() for n in noms)
    assert any("franc" in n.lower() for n in noms)
    assert any("espanyol" in n.lower() for n in noms)
    assert all(s["url"].startswith("http") for s in info["sistemes"])
    assert any(g["cerca"] == "matricula escolar" for g in info["gestions"])
    assert info["calendari_oficial"].startswith("http")
