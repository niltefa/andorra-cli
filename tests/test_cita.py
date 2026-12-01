from __future__ import annotations

from datetime import datetime

from andorra_cli.packs import cita
from tests.conftest import FakeClient

BRANCHES_RAW = [
    {
        "id": "b1",
        "name": "Immigració",
        "addressLine1": "Camí de la Grau",
        "addressLine2": "Edifici Prat del Rull",
        "addressCity": "Andorra la Vella",
        "addressZip": "AD500",
        "phone": "150",
        "email": "immig@govern.ad",
    },
    {"id": "b2", "name": "Consum"},  # minimal: no address/phone/email
]


def test_norm_and_match():
    assert cita._norm("Immigració") == "immigracio"
    assert cita._norm(None) == ""
    items = [{"nom": "Sol·licitud inicial"}, {"nom": "Renovació"}]
    assert cita._match(items, "inicial")["nom"] == "Sol·licitud inicial"  # substring
    assert cita._match(items, "Renovació")["nom"] == "Renovació"  # exact
    assert cita._match(items, "") is None
    assert cita._match(items, "res de res") is None


def test_resolve_office_and_service():
    jsons = {
        "/services": [{"id": "s1", "name": "Renovació"}, {"id": "s2", "name": "Sol·licitud inicial"}],
        "/branches": [{"id": "b1", "name": "Immigració"}, {"id": "b2", "name": "Consum"}],
    }
    out = cita.resolve("immig", "renov", client=FakeClient(jsons=jsons))
    assert out == {
        "branch_id": "b1",
        "branch_name": "Immigració",
        "service_id": "s1",
        "service_name": "Renovació",
    }


def test_resolve_misses():
    jsons = {
        "/services": [{"id": "s1", "name": "Renovació"}],
        "/branches": [{"id": "b1", "name": "Immigració"}],
    }
    client = FakeClient(jsons=jsons)
    assert cita.resolve("no existeix", "x", client=client) is None  # office not found
    assert cita.resolve("immig", "no existeix", client=client) is None  # service not found


def test_value_handles_string_and_dict():
    assert cita._value("09:00", "time") == "09:00"
    assert cita._value({"time": "10:15"}, "time") == "10:15"
    assert cita._value({"other": 1}, "time") is None


def test_branch_with_and_without_address():
    full = cita._branch(BRANCHES_RAW[0])
    assert full["id"] == "b1" and full["nom"] == "Immigració"
    assert full["adreca"] == "Camí de la Grau, Edifici Prat del Rull"
    assert full["cp"] == "AD500" and full["telefon"] == "150"
    minimal = cita._branch(BRANCHES_RAW[1])
    assert minimal["adreca"] is None and minimal["telefon"] is None and minimal["email"] is None


def test_branches():
    out = cita.branches(client=FakeClient(payload=BRANCHES_RAW))
    assert [b["nom"] for b in out] == ["Immigració", "Consum"]


def test_services():
    raw = [{"id": "s1", "name": "Sol·licitud inicial"}, {"id": "s2", "name": "Renovació"}]
    out = cita.services("b1", client=FakeClient(payload=raw))
    assert out == [{"id": "s1", "nom": "Sol·licitud inicial"}, {"id": "s2", "nom": "Renovació"}]


def test_dates_skips_entries_without_date():
    raw = [{"date": "2026-12-10"}, {"nodate": 1}, {"date": "2026-12-11"}]
    assert cita.dates("b1", "s1", client=FakeClient(payload=raw)) == ["2026-12-10", "2026-12-11"]


def test_times_accepts_dicts_and_strings():
    raw = [{"time": "09:00"}, "10:00", {"other": 1}]
    assert cita.times("b1", "s1", "2026-12-10", client=FakeClient(payload=raw)) == ["09:00", "10:00"]


# --- snapshot (warmer fallback) ---

def _snapshot_jsons():
    return {
        "/times": [{"time": "09:00"}, {"time": "09:15"}],
        "/dates": [{"date": "2026-12-10"}],
        "/services": [{"id": "s1", "name": "Sol·licitud inicial Immigració"}],
        "/branches": [{"id": "b1", "name": "Immigració", "addressLine1": "Camí X"}],
    }


def test_build_snapshot():
    fixed = datetime(2026, 11, 26, 18, 30)
    snap = cita.build_snapshot(client=FakeClient(jsons=_snapshot_jsons()), now=lambda: fixed)
    assert snap["generat"] == "2026-11-26T18:30"
    assert len(snap["serveis"]) == 1
    entry = snap["serveis"][0]
    assert entry["oficina"] == "Immigració"
    assert entry["primera"] == "2026-12-10"
    assert entry["disponibilitat"][0]["hores"] == ["09:00", "09:15"]


def test_build_snapshot_skips_service_on_error():
    js = _snapshot_jsons()
    js["/dates"] = "__raise__"  # dates fail → that service is skipped
    snap = cita.build_snapshot(client=FakeClient(jsons=js), now=lambda: datetime(2026, 11, 26, 18, 30))
    assert snap["serveis"] == []


def test_load_snapshot_missing_and_invalid(tmp_path):
    # missing file → None
    assert cita.load_snapshot(str(tmp_path)) is None
    # invalid JSON → None
    bad = tmp_path / cita.SNAPSHOT_FILE
    bad.write_text("not json", encoding="utf-8")
    assert cita.load_snapshot(str(tmp_path)) is None
    # a JSON list (not a dict) → None
    bad.write_text("[1,2]", encoding="utf-8")
    assert cita.load_snapshot(str(tmp_path)) is None


def test_load_snapshot_valid(tmp_path):
    (tmp_path / cita.SNAPSHOT_FILE).write_text(
        '{"generat":"2026-11-26T18:30","serveis":[]}', encoding="utf-8"
    )
    data = cita.load_snapshot(str(tmp_path))
    assert data["generat"] == "2026-11-26T18:30"


SNAP = {
    "generat": "2026-11-26T18:30",
    "serveis": [
        {"oficina": "Immigració", "servei": "Sol·licitud inicial Immigració",
         "disponibilitat": [{"data": "2026-12-10", "hores": ["09:00"]}], "primera": "2026-12-10"},
    ],
}


def test_cached_lookup_matches_and_misses():
    hit = cita.cached_lookup(SNAP, "immig", "inicial")
    assert hit["primera"] == "2026-12-10"
    assert cita.cached_lookup(SNAP, "immig", "no existeix") is None
    assert cita.cached_lookup(None, "immig", "inicial") is None
    assert cita.cached_lookup(SNAP, "", "inicial") is None
