from __future__ import annotations

from andorra_cli.packs import salut
from tests.conftest import FakeClient

_HOSP = {"elements": [{"type": "node", "id": 1, "lat": 42.50, "lon": 1.53,
                       "tags": {"name": "Hospital Meritxell", "addr:city": "Escaldes-Engordany"}}]}
_CLIN = {"elements": [
    {"type": "node", "id": 1, "lat": 42.50, "lon": 1.53,
     "tags": {"name": "Hospital Meritxell", "addr:city": "Escaldes-Engordany"}},  # dup -> skipped
    {"type": "node", "id": 2, "lat": 42.51, "lon": 1.52,
     "tags": {"name": "Clínica Test", "phone": "+376 800000"}},
]}
_DOCT = {"elements": [{"type": "way", "id": 3, "center": {"lat": 42.56, "lon": 1.60},
                       "tags": {"name": "Consultori Canillo"}}]}


def test_centres_live_merges_dedupes_and_skips():
    client = FakeClient(jsons={"hospital": _HOSP, "clinic": _CLIN, "doctors": _DOCT})
    out = salut.centres(client=client)
    assert out["total"] == 3  # the duplicate hospital in the clinic payload is collapsed
    assert {c["tipus"] for c in out["centres"]} == {"hospital", "clinic", "doctors"}
    hosp = next(c for c in out["centres"] if c["nom"] == "Hospital Meritxell")
    assert hosp["parroquia"] == "Escaldes-Engordany"
    consultori = next(c for c in out["centres"] if c["nom"] == "Consultori Canillo")
    assert consultori["lat"] == 42.56  # way centre used as coordinates


def test_centres_all_unreachable_is_empty():
    out = salut.centres(client=FakeClient())  # no stub -> every Overpass query fails
    assert out["centres"] == [] and out["total"] == 0
    assert out["disponible"] is False  # all Overpass kinds down, not "no health centres"


def test_info_has_urgencies_hospital_and_official_links():
    data = salut.info()
    numeros = {u["numero"] for u in data["urgencies"]}
    assert "116" in numeros and "112" in numeros
    assert data["hospital"]["nom"] == "Hospital Nostra Senyora de Meritxell"
    assert data["hospital"]["parroquia"] == "Escaldes-Engordany"
    # every resource is an official https link
    assert data["recursos"]
    assert all(r["url"].startswith("https://") for r in data["recursos"])
    hosts = " ".join(r["url"] for r in data["recursos"])
    assert "saas.ad" in hosts and "govern.ad" in hosts and "cass.ad" in hosts
    temes = {r["tema"] for r in data["recursos"]}
    assert any("Metge referent" in t for t in temes)
    assert any("Salut mental" in t for t in temes)
    assert "farmacia_guardia" in data["nota"]


# ------------------------------------------ official CAP + hospital directory ---
from andorra_cli import tools  # noqa: E402

_HEALTH_POINTS = {
    "success": True,
    "result": [
        {"id": 35, "category_id": 1, "title": "Hospital Nostra Senyora de Meritxell",
         "text": "&nbsp;Av. Fiter i Rossell, 1-13, AD700 Escaldes-Engordany",
         "lat": "42.511", "lng": "1.54", "category": {"title": "Hospital"}},
        {"id": 37, "category_id": 4, "title": "Centre d'Atenció Primària d'Encamp",
         "text": "<p>C. Prat del Bau<br />  TEL.: 831 711<br />  Correu electrònic:&nbsp;cap.encamp@saas.ad</p>    <p>Horari setmanal:&nbsp;07.30-20.30 hores<br />  Horari festius i cap de setmana:&nbsp;09.00-12.00 hores</p>  ",
         "lat": "42.536", "lng": "1.58", "category": {"title": "Centres d'Atenció Primaria"}},
        {"id": 99, "category_id": 7, "title": "Aparcament X", "text": "40 places",
         "category": {"title": "Aparcaments"}},  # non-health -> ignored
    ],
}


def test_flatten_and_field_helpers():
    lines = salut._flatten("<p>C. Prat del Bau<br />  TEL.: 831 711<br />  Correu electrònic:&nbsp;cap.encamp@saas.ad</p>")
    assert lines[0] == "C. Prat del Bau"
    assert salut._telefon(lines) == "831 711"
    assert salut._email(lines) == "cap.encamp@saas.ad"
    assert salut._adreca(lines) == "C. Prat del Bau"
    assert salut._telefon(["no phone here"]) is None
    assert salut._email(["no mail"]) is None
    assert salut._adreca(["TEL.: 1", "Correu: x", "Horari setmanal: y"]) is None
    assert salut._horari(["C. X", "TEL.: 1"]) is None


def test_parse_centres_oficials_fields_and_order():
    pts = [p for p in salut.roads.parse_points(_HEALTH_POINTS) if p.category_id in (1, 4)]
    rows = salut.parse_centres_oficials(pts)
    assert [r["tipus"] for r in rows] == ["Hospital", "CAP"]  # hospital first
    hosp = rows[0]
    assert hosp["adreca"].startswith("Av. Fiter i Rossell") and hosp["telefon"] is None
    cap = rows[1]
    assert cap["telefon"] == "831 711" and cap["email"] == "cap.encamp@saas.ad"
    assert cap["adreca"] == "C. Prat del Bau"
    assert "Horari setmanal" in cap["horari"] and "festius" in cap["horari"]
    assert cap["lat"] == 42.536


def test_centres_oficials_tool_and_filter():
    client = FakeClient(payload=_HEALTH_POINTS)
    out = tools.salut_centres_oficials(client=client)
    assert out["total"] == 2 and out["centres"][0]["tipus"] == "Hospital"
    assert "SAAS" in out["font"]
    enc = salut.centres_oficials(query="encamp", client=FakeClient(payload=_HEALTH_POINTS))
    assert enc["total"] == 1 and enc["centres"][0]["nom"].endswith("Encamp")
    none = salut.centres_oficials(query="zzz-cap", client=FakeClient(payload=_HEALTH_POINTS))
    assert none["total"] == 0
