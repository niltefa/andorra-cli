from __future__ import annotations

from andorra_cli.packs import allaus


def test_butlleti_reference_is_complete_and_honest():
    b = allaus.butlleti()
    assert b["font"] == "https://www.meteo.ad/estatneu"
    # full European 1-5 scale, in order, each with a meaning
    assert [e["nivell"] for e in b["escala"]] == [1, 2, 3, 4, 5]
    assert b["escala"][0]["nom"] == "Feble" and b["escala"][4]["nom"] == "Molt fort"
    assert all(e["significat"] for e in b["escala"])
    assert b["zones"] == ["Nord", "Centre", "Sud"]
    # must never claim a live level
    assert "nivell_actual" not in b and "nivell" not in b
    assert "no dono un nivell en viu" in b["nota"]
