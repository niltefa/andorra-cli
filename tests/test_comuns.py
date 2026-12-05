from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import comuns
from tests.conftest import FakeClient

_ENCAMP = "https://tramits.comuencamp.ad/Ciutadania/"
_CAT_HTML = (
    '<div class="LlistatTramits"><table>'
    "<tr><td class=\"titol\"><a class=\"Titol\" href='DetallTramit.aspx?IdTramit=290'>Acreditació de subjectes</a></td></tr>"
    '<tr><td><a class="Titol" href="DetallTramit.aspx?IdTema=2&IdTramit=15">Foc i lloc</a></td></tr>'
    "<tr><td><a href='DetallTramit.aspx?IdTramit=290'>Duplicat</a></td></tr>"  # dup id -> skipped
    "<tr><td><a href='DetallTramit.aspx?IdTramit=99'></a></td></tr>"  # empty title -> skipped
    '<tr><td><a href="AltraPagina.aspx?x=1">No es tramit</a></td></tr>'  # not a tràmit
    "</table></div>"
).encode("utf-8")


def test_norm_handles_accents_and_none():
    assert comuns._norm("Sant Julià de Lòria") == "sant julia de loria"
    assert comuns._norm("Escaldes-Engordany") == "escaldes engordany"
    assert comuns._norm(None) == ""


def test_comuns_returns_seven_public_entries():
    data = comuns.comuns()
    assert len(data) == 7
    for c in data:
        assert set(c) == {"parroquia", "web", "seu", "telefon", "adreca", "lat", "lon"}
        assert c["web"].startswith("https://")
        assert c["seu"] is None or c["seu"].startswith("https://")
        assert c["telefon"].startswith("+376")
        assert isinstance(c["lat"], float) and isinstance(c["lon"], float)
    # all seven parishes present
    noms = {c["parroquia"] for c in data}
    assert "La Massana" in noms and "Escaldes-Engordany" in noms


def test_comu_exact_and_alias_match():
    assert comuns.comu("Encamp")["parroquia"] == "Encamp"
    assert comuns.comu("ESCALDES")["parroquia"] == "Escaldes-Engordany"
    # alias: Laurèdia is Sant Julià de Lòria; Pas de la Casa is in Encamp
    assert comuns.comu("lauredia")["parroquia"] == "Sant Julià de Lòria"
    assert comuns.comu("pas de la casa")["parroquia"] == "Encamp"


def test_comu_fuzzy_substring_match():
    # not an exact key → resolved by the substring pass
    assert comuns.comu("comú d'Encamp")["parroquia"] == "Encamp"
    assert comuns.comu("massana")["parroquia"] == "La Massana"


def test_comu_empty_and_unknown_return_none():
    assert comuns.comu("") is None
    assert comuns.comu("   ") is None
    assert comuns.comu("Narnia") is None


def test_la_massana_seu_is_honestly_none():
    massana = comuns.comu("La Massana")
    assert massana["seu"] is None  # no distinct online-procedures URL verified
    assert massana["web"] == "https://www.lamassana.ad/"


def test_parse_tramits_extracts_dedupes_and_skips():
    rows = comuns.parse_tramits(_CAT_HTML, _ENCAMP)
    assert [(r["id"], r["titol"]) for r in rows] == [
        ("290", "Acreditació de subjectes"),
        ("15", "Foc i lloc"),
    ]  # duplicate id, empty title and non-tràmit anchor all dropped
    assert rows[0]["url"] == _ENCAMP + "DetallTramit.aspx?IdTramit=290"


def test_tramits_live_for_ecityclic_comu_with_filter():
    client = FakeClient(bodies={_ENCAMP + "TramitsTemes.aspx": _CAT_HTML})
    out = comuns.tramits("Encamp", client=client)
    assert out["parroquia"] == "Encamp" and out["total"] == 2
    filtered = comuns.tramits("Encamp", query="foc", client=client)
    assert filtered["total"] == 1 and filtered["tramits"][0]["titol"] == "Foc i lloc"


def test_tramits_without_catalogue_sends_to_seu():
    out = comuns.tramits("La Massana")  # no ecityclic -> no network
    assert out["tramits"] == [] and out["total"] == 0
    assert out["seu"].startswith("https://")


def test_tramits_fetch_failure_is_not_fatal():
    client = FakeClient(raise_for={_ENCAMP + "TramitsTemes.aspx"})
    out = comuns.tramits("Encamp", client=client)
    assert out["tramits"] == [] and out["total"] == 0  # caught, empty
    assert out["disponible"] is False  # source down, not "zero procedures"


def test_tramits_unknown_parish_is_none():
    assert comuns.tramits("Barcelona") is None


def test_comu_tramits_tool():
    client = FakeClient(bodies={_ENCAMP + "TramitsTemes.aspx": _CAT_HTML})
    assert tools.comu_tramits("Encamp", client=client)["total"] == 2
    assert tools.comu_tramits("Barcelona", client=client)["trobat"] is False
