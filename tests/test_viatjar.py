from __future__ import annotations

from andorra_cli.packs import viatjar
from tests.conftest import FakeClient

_PORTAL_HTML = (
    b'<nav>'
    b'<a href="/ca/tematiques/turisme-i-viatges/viatjar-a-l-estranger/passaport">Passaport</a>'
    b'<a href="https://www.govern.ad/ca/tematiques/turisme-i-viatges/viatjar-a-l-estranger/visats"> Visats <b>turistics</b> </a>'
    b'<a href="/ca/tematiques/turisme-i-viatges/viatjar-a-l-estranger/passaport?x=1">Passaport</a>'  # dup
    b'<a href="/ca/una-altra-seccio">Res a veure</a>'  # non-portal -> skipped
    b'<a href="/ca/tematiques/turisme-i-viatges/viatjar-a-l-estranger/buit"></a>'  # empty text -> skipped
    b'<a href="/ca/tematiques/turisme-i-viatges/viatjar-a-l-estranger/llarg">' + b'x' * 90 + b'</a>'  # too long
    b'</nav>'
)


def test_parse_resources_dedupes_and_filters():
    res = viatjar.parse_resources(_PORTAL_HTML)
    assert [r["titol"] for r in res] == ["Passaport", "Visats turistics"]
    # root-relative link made absolute; already-absolute left intact
    assert res[0]["url"] == "https://www.govern.ad/ca/tematiques/turisme-i-viatges/viatjar-a-l-estranger/passaport"
    assert res[1]["url"].endswith("/viatjar-a-l-estranger/visats")


def test_requisits_live_and_failure():
    ok = viatjar.requisits(client=FakeClient(body=_PORTAL_HTML))
    assert ok["portal"] == viatjar.PORTAL_ESTRANGER
    assert any(r["titol"] == "Passaport" for r in ok["recursos"])
    # a fetch failure never raises; just yields no resources
    down = viatjar.requisits(client=FakeClient(raise_for={viatjar.PORTAL_ESTRANGER}))
    assert down["recursos"] == []


def test_info_structure_and_links():
    info = viatjar.info()
    assert info["bus"]["web"] == "https://www.andbus.net"
    assert any("aeroport" in d.lower() for d in info["bus"]["destinacions"])
    assert info["aeroport_andorra"]["operador_vols"] == "Chalair"
    assert info["aeroport_andorra"]["reserva"].startswith("https://www.chalair")
    codes = {a["nom"] for a in info["aeroports_propers"]}
    assert any("BCN" in c for c in codes) and any("LEU" in c for c in codes)
    # every nearby airport links to an official site
    assert all(a["web"].startswith("https://") for a in info["aeroports_propers"])


def test_no_invented_prices():
    # honest link-out: never a price anywhere in the payload
    assert "€" not in str(viatjar.info())
