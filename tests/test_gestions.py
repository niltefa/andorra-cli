from __future__ import annotations

import pytest

from andorra_cli.core import http
from andorra_cli.packs import gestions
from tests.conftest import FakeClient

SEARCH_HTML = """
<div class="card-list">
  <a href="/tramits/renovacio-del-permis-de-conduir/p/GV000303">
    <div class="card"><div class="card-section-h2">
      <h2 class="card-se">Renovaci&#xf3;&#x20;del&#x20;perm&#xed;s&#x20;de&#x20;conduir</h2>
    </div></div>
  </a>
  <a href="/tramits/duplicat-tarja-immigracio/p/GV000498">
    <div class="card"><h2 class="x">Duplicat tarja immigraci&#xf3;</h2></div>
  </a>
  <a href="/tramits/renovacio-del-permis-de-conduir/p/GV000303">
    <div class="card"><h2>DUP (same code, skipped)</h2></div>
  </a>
  <a href="/tramits/no-heading/p/GV000999"><span>Sense t&#xed;tol h2</span></a>
</div>
""".encode("utf-8")


def test_taxonomy_and_portals_have_official_links():
    temes = gestions.tematiques()
    assert len(temes) == len(gestions.TEMATIQUES)
    assert all(t["url"].startswith("https://www.e-tramits.ad/tramits/ca/") for t in temes)
    assert any(t["nom"] == "Salut" for t in temes)
    perfils = gestions.perfils()
    assert any(p["nom"] == "Persona immigrant" for p in perfils)
    portals = gestions.portals()
    claus = {p["clau"] for p in portals}
    assert {"seu-electronica", "cita-previa", "impostos", "immigracio", "cass"} <= claus
    cita = next(p for p in portals if p["clau"] == "cita-previa")
    assert cita["telefon"] == "150"


def test_certificat_digital_official_links():
    data = gestions.certificat_digital()
    assert "certificat digital" in data["descripcio"].lower()
    enllacos = data["enllacos"]
    assert len(enllacos) == len(gestions.CERTIFICAT_DIGITAL)
    # every link is an official govern.ad page
    assert all(e["url"].startswith("https://") and "govern.ad" in e["url"] for e in enllacos)
    temes = {e["tema"] for e in enllacos}
    assert "Activa el teu certificat" in temes and "Signatura electrònica" in temes
    assert "signaturaelectronica.ad" in data["font"]


def test_accessos_are_link_or_search():
    acc = gestions.accessos()
    assert any(a["servei"] == "CASS" for a in acc)
    # every entry gives either a verified url or a suggested catalogue search
    assert all(("url" in a) or ("cerca" in a) for a in acc)
    cita = next(a for a in acc if a["servei"] == "Impostos" and a["gestio"] == "Cita prèvia")
    assert cita["url"].startswith("https://www.impostos.ad")


def test_clean_decodes_numeric_entities_and_strips_tags():
    assert gestions._clean("<h2>Renovaci&#xf3; del perm&#xed;s</h2>") == "Renovació del permís"
    assert gestions._clean("A &amp;  B") == "A & B"


def test_parse_search_dedupes_and_extracts_title_code_url():
    rows = gestions.parse_search(SEARCH_HTML.decode())
    # three distinct codes (the duplicate GV000303 is skipped once)
    assert [r["codi"] for r in rows] == ["GV000303", "GV000498", "GV000999"]
    assert rows[0]["titol"] == "Renovació del permís de conduir"
    assert rows[0]["url"] == "https://www.e-tramits.ad/tramits/renovacio-del-permis-de-conduir/p/GV000303"
    # a result without an <h2> falls back to cleaned inner text
    assert rows[2]["titol"] == "Sense títol h2"


def test_cercar_builds_url_and_parses():
    r = gestions.cercar("permís de conduir", client=FakeClient(body=SEARCH_HTML))
    assert r["query"] == "permís de conduir"
    assert "q=perm%C3%ADs%20de%20conduir" in r["url"]
    assert r["total"] == 3 and r["resultats"][0]["codi"] == "GV000303"
    assert "e-tramits.ad" in r["font"]


def test_cercar_limit():
    r = gestions.cercar("x", limit=1, client=FakeClient(body=SEARCH_HTML))
    assert len(r["resultats"]) == 1


def test_cercar_propagates_http_error():
    url = f"{gestions.SEARCH_URL}?q=x"
    with pytest.raises(http.HttpError):
        gestions.cercar("x", client=FakeClient(raise_for={url}))


# --- procedure detail (fitxa) ---

DETALL_HTML = """
<h1>Primera matriculaci&oacute; d&#x2019;un vehicle</h1>
<meta name="description" content="Matricular un vehicle nou">
<ul>
<li><div class="pdp-section-text">
  <div class="product-details__card__tit"><h2>Requisits previs</h2></div>
  <p>Cal el certificat d&#x27;asseguran&ccedil;a vigent.</p>
</div></li>
<li><div class="pdp-section-text">
  <div class="product-details__card__tit"><h2>Preu</h2></div>
  <p>250,00 &euro;</p>
</div></li>
<li><div class="pdp-section-text">
  <div class="product-details__card__tit"><h2>Secci&oacute; buida</h2></div>
</div></li>
</ul>
<div class="product-details__aside__item--form__button">Afegir al carret</div>
""".encode("utf-8")


def test_detall_url_from_code_path_and_full():
    base = gestions.BASE
    assert gestions._detall_url("GV000303") == f"{base}/tramits/p/GV000303"
    assert gestions._detall_url("/tramits/foo/p/GV000303") == f"{base}/tramits/p/GV000303"
    full = f"{base}/tramits/x/p/GV000303"
    assert gestions._detall_url(full) == full
    # non-alphanumerics in a bare code are dropped
    assert gestions._detall_url("gv-00 3!") == f"{base}/tramits/p/gv003"


def test_parse_detall_extracts_sections_and_skips_empty():
    data = gestions.parse_detall(DETALL_HTML.decode())
    assert data["titol"] == "Primera matriculació d’un vehicle"
    assert data["resum"] == "Matricular un vehicle nou"
    titols = [s["titol"] for s in data["seccions"]]
    assert titols == ["Requisits previs", "Preu"]  # empty section dropped
    preu = next(s for s in data["seccions"] if s["titol"] == "Preu")
    assert preu["contingut"] == "250,00 €"
    req = next(s for s in data["seccions"] if s["titol"] == "Requisits previs")
    assert req["contingut"] == "Cal el certificat d'assegurança vigent."


def test_parse_detall_missing_h1_and_meta():
    data = gestions.parse_detall("<div>res</div>")
    assert data["titol"] is None and data["resum"] is None and data["seccions"] == []


def test_parse_detall_section_without_following_stop():
    # a section whose content has no stop token exercises the slice fallback
    html = 'product-details__card__tit"><h2>Preu</h2></div><p>10 euros</p>'
    data = gestions.parse_detall(html)
    assert data["seccions"] == [{"titol": "Preu", "contingut": "10 euros"}]


def test_detall_fetches_and_annotates():
    r = gestions.detall("GV000365", client=FakeClient(body=DETALL_HTML))
    assert r["url"] == f"{gestions.BASE}/tramits/p/GV000365"
    assert "e-tramits.ad" in r["font"]
    assert any(s["titol"] == "Preu" for s in r["seccions"])


def test_detall_propagates_http_error():
    url = f"{gestions.BASE}/tramits/p/GV000365"
    with pytest.raises(http.HttpError):
        gestions.detall("GV000365", client=FakeClient(raise_for={url}))


def test_gestio_assistida_live_tramit_fitxa_and_signing_guide():
    from urllib.parse import quote

    # cercar returns the search page; detall returns the fitxa (what to prepare)
    codi = gestions.cercar("permís de conduir", client=FakeClient(body=SEARCH_HTML))["resultats"][0]["codi"]
    client = FakeClient(bodies={
        f"{gestions.SEARCH_URL}?q={quote('permís de conduir')}": SEARCH_HTML,
        gestions._detall_url(codi): DETALL_HTML,
    })
    out = gestions.gestio_assistida("permís de conduir", client=client)
    assert out["tramits_oficials"]  # resolved live from the Seu
    assert out["fitxa"] and any(s["titol"] == "Requisits previs" for s in out["fitxa"]["seccions"])
    assert out["preparacio"] and out["com_signar"]["passos"] and out["com_signar"]["requisits"]
    assert "Cartera Digital" in " ".join(out["com_signar"]["passos"])
    assert out["certificat"]  # certificate links included


def test_gestio_assistida_tolerates_fitxa_failure():
    # the tràmit resolves but its detail page fails → fitxa is None, rest intact
    codi = gestions.cercar("x", client=FakeClient(body=SEARCH_HTML))["resultats"][0]["codi"]
    client = FakeClient(body=SEARCH_HTML, raise_for={gestions._detall_url(codi)})
    out = gestions.gestio_assistida("x", client=client)
    assert out["tramits_oficials"] and out["fitxa"] is None


def test_gestio_assistida_survives_seu_down():
    # a Seu outage never breaks the guide; the tràmit list is just empty
    out = gestions.gestio_assistida("x", client=FakeClient())
    assert out["tramits_oficials"] == [] and out["fitxa"] is None and out["com_signar"]["passos"]
    assert out["resultats_disponible"] is False  # Seu down, not "no matching procedures"


def test_gestio_assistida_tool():
    from andorra_cli import tools

    out = tools.gestio_assistida("permís de conduir", client=FakeClient(body=SEARCH_HTML))
    assert out["tramits_oficials"] and out["com_signar"]["passos"]
