from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import telecom
from tests.conftest import FakeClient

_EVENTS = [
    {"date": "2026-11-28", "day": "dissabte", "time": "14:00",
     "match": {"home": "UD LAS PALMAS", "away": "FC ANDORRA"},
     "competition": "LALIGA HYPERMOTION", "category": "football", "duration": 110,
     "channels": [{"name": "LaLiga TV BAR 2", "dial": 601}, {"name": "", "dial": 0}]},
    {"date": "2026-11-28", "day": "dissabte", "time": "18:00",
     "match": {"home": "MORABANC ANDORRA", "away": "REAL MADRID"},
     "competition": "ACB", "category": "basketball", "duration": 120,
     "channels": [{"name": "DAZN 1", "dial": 700}]},
    {"date": "2026-11-28", "time": "20:00", "match": {"home": "", "away": ""},
     "category": "other", "channels": []},  # no home -> skipped
]


def test_parse_esports_normalizes_and_flags_bar():
    out = telecom.parse_esports(_EVENTS)
    assert len(out) == 2  # the home-less event is dropped
    futbol = out[0]
    assert futbol["titol"] == "UD LAS PALMAS - FC ANDORRA" and futbol["al_bar"] is True
    assert futbol["canals"] == [{"nom": "LaLiga TV BAR 2", "dial": 601}]  # blank channel dropped
    assert out[1]["al_bar"] is False  # DAZN 1 is not a "bar" channel


def test_parse_esports_non_list():
    assert telecom.parse_esports({"error": "x"}) == []


def test_programacio_esportiva_filters():
    client = FakeClient(payload=_EVENTS)
    assert len(telecom.programacio_esportiva(categoria="futbol", client=client)) == 1  # alias
    assert len(telecom.programacio_esportiva(categoria="basketball", client=client)) == 1  # direct key
    assert len(telecom.programacio_esportiva(query="andorra", client=client)) == 2
    assert len(telecom.programacio_esportiva(nomes_bar=True, client=client)) == 1
    assert len(telecom.programacio_esportiva(limit=1, client=client)) == 1


def test_telecom_esports_tool():
    out = tools.telecom_esports(query="FC Andorra", client=FakeClient(payload=_EVENTS))
    assert out["count"] == 1 and out["esports"][0]["categoria"] == "football"
    assert out["pagina"] == telecom.PROGRAMACIO_ESPORTIVA_URL


def test_info_telecom_and_radios():
    d = telecom.info()
    at = d["andorra_telecom"]
    assert at["web"].startswith("https://") and at["esim_turista"].startswith("https://")
    assert any("mòbil" in s.lower() for s in at["serveis"])
    assert d["rtva"]["web"] == "https://www.rtva.ad"
    radios = d["radios"]
    assert len(radios) >= 5
    assert all(r["fm"] and r["tipus"] for r in radios)
    rna = next(r for r in radios if "RNA" in r["nom"])
    assert rna["fm"] == "94.3" and rna["web"].startswith("https://")
    # orientative note + never states prices
    assert "orientativ" in d["radios_nota"].lower()
    assert "€" not in str(d)
