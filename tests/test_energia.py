from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import energia
from tests.conftest import FakeClient


def test_parse_avisos_filters_to_dicts():
    assert energia.parse_avisos([{"zona": "Encamp"}, "soroll", 3]) == [{"zona": "Encamp"}]
    assert energia.parse_avisos({"not": "a list"}) == []


def test_talls_no_warnings():
    out = energia.talls(client=FakeClient(payload=[]))
    assert out["actius"] == 0 and out["avisos"] == []
    assert "no publica cap avís" in out["nota"]
    assert out["pagina"] == energia.TALLS_PAGE


def test_talls_with_warnings():
    out = energia.talls(client=FakeClient(payload=[{"zona": "Encamp", "estat": "tall"}]))
    assert out["actius"] == 1 and out["avisos"][0]["zona"] == "Encamp"
    assert "ara mateix" in out["nota"]


def test_talls_fetch_failure_is_not_fatal():
    out = energia.talls(client=FakeClient(raise_for={energia.API_AVISOS}))
    # FEDA unreachable must read as "could not check", NOT as a reassuring all-clear.
    assert out["actius"] == 0 and out["avisos"] == []
    assert out["disponible"] is False and "no he pogut" in out["nota"].lower()


def test_feda_talls_tool():
    out = tools.feda_talls(client=FakeClient(payload=[]))
    assert out["actius"] == 0 and "FEDA" in out["font"]
