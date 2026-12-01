from __future__ import annotations

from andorra_cli.packs import esqui


def test_estacions():
    es = esqui.estacions()
    assert len(es) == 3 and es[0]["nom"] == "Grandvalira"
    assert all(e["estat_pistes"].startswith("https://") and e["webcams"].startswith("https://") for e in es)
    assert all(e["web"].startswith("https://") for e in es)
    es[0]["nom"] = "X"  # mutating the returned copy must not affect the source
    assert esqui.estacions()[0]["nom"] == "Grandvalira"


def test_webcams_all():
    cams = esqui.webcams()
    assert len(cams) == len(esqui.CAMERES) >= 12
    # every camera carries a direct live-image URL + its official page
    assert all(c["imatge"].startswith("https://wtvpict.feratel.com/picture/35/") for c in cams)
    assert all(c["imatge"].endswith(".jpeg") for c in cams)
    assert all(c["pagina"].startswith("https://www.feratel.com/webcams/andorra/") for c in cams)
    assert all(c["proveidor"] == "Feratel (webtv)" for c in cams)
    assert {c["estacio"] for c in cams} == {"Grandvalira", "Pal Arinsal", "Ordino Arcalís"}
    # almost every camera also has an animated timelapse clip (mp4)…
    withvideo = [c for c in cams if "video" in c]
    assert all(c["video"].startswith("https://stsfc001.feratel.com/streams/latest/1/") for c in withvideo)
    assert all(c["video"].endswith(".mp4?dcsdesign=WTP_feratel.com") for c in withvideo)
    # …except the FlyingCam, which has no clip (we don't invent one)
    flying = [c for c in cams if c["nom"].endswith("FlyingCam")][0]
    assert "video" not in flying
    assert len(withvideo) == len(cams) - 1
    # never fabricates a snapshot / price
    assert "€" not in str(cams)


def test_webcams_filter_by_resort():
    # fragment matches the RESORT name → every camera of that resort
    gv = esqui.webcams("grandvalira")
    assert gv and all(c["estacio"] == "Grandvalira" for c in gv)
    assert esqui.webcams("ARCALÍS")[0]["estacio"] == "Ordino Arcalís"


def test_webcams_filter_by_spot():
    # fragment matches only the CAMERA name (not the resort) → just that spot
    sol = esqui.webcams("soldeu")
    assert len(sol) == 2 and all("Soldeu" in c["nom"] for c in sol)
    assert all(c["estacio"] == "Grandvalira" for c in sol)


def test_webcams_filter_no_match():
    assert esqui.webcams("baqueira") == []


def test_forfait():
    f = esqui.forfait()
    assert f["comprar"]["plataforma"].startswith("https://")
    assert len(f["estacions"]) == 3 and all(e["web"].startswith("https://") for e in f["estacions"])
    assert f["nordica"][0]["web"].startswith("https://")
    assert "forfet" in f["tramit_oficial"]["cerca"]
    assert any("Andorra Pass" in p for p in f["passis_temporada"])
    assert "comu_info" in f["subvencions"]
    # never states a price
    assert "€" not in str(f)
