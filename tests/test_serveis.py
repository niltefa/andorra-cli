from __future__ import annotations

from andorra_cli.packs import serveis


def test_emergencies_and_web_and_directori():
    em = serveis.emergencies()
    assert any(s.valor == "112" for s in em)
    assert em[0].to_dict()["valor"] == "112"
    webs = serveis.serveis_web()
    assert webs and all(s.valor.startswith("https://") and s.nota == "" for s in webs)
    d = serveis.directori()
    assert d["emergencies"][0]["valor"] == "112" and len(d["serveis_web"]) == len(serveis.SERVEIS_WEB)
