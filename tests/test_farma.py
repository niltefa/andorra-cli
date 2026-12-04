from __future__ import annotations

import json
from datetime import date

from andorra_cli import tools
from andorra_cli.core import http
from andorra_cli.packs import farma

MONTH = {
    "any": 2026, "mes": 11, "mes_nom": "novembre",
    "font": "https://www.govern.ad/documents/d/guest/farmacies_guardia_novembre_2026?download=true",
    "dies": {
        "25": {
            "setmana": "Dimecres",
            "dia_farmacia": "F. El Consell", "dia_adreca": "C/ Prat de la Creu 87 Andorra Tel. 819219",
            "nit_farmacia": "F. El Consell", "nit_adreca": "C/ Prat de la Creu 87 Andorra Tel. 819219",
        },
    },
    "pas": [
        {"periode": "Del 23 al 29 de novembre", "farmacia": "F. de les Pistes",
         "adreca": "Avda. d’Encamp 9", "telefon": "856580-645555", "dia_ini": 23, "dia_fi": 29},
    ],
}


def _write(tmp_path, data=MONTH, year=2026, month=11):
    path = tmp_path / farma.data_file(year, month)
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(tmp_path)


def test_pdf_url_and_data_file():
    assert farma.pdf_url(2026, 11).endswith("farmacies_guardia_novembre_2026?download=true")
    assert farma.data_file(2026, 3) == "guardia_2026_03.json"


def test_load_ok_and_missing(tmp_path):
    data_dir = _write(tmp_path)
    assert farma.load(data_dir, 2026, 11)["any"] == 2026
    assert farma.load(data_dir, 2026, 12) is None  # file absent -> None


def test_load_invalid_json(tmp_path):
    (tmp_path / farma.data_file(2026, 11)).write_text("{not json", encoding="utf-8")
    assert farma.load(str(tmp_path), 2026, 11) is None


def test_avui_hit_and_pas():
    out = farma.avui(MONTH, 25)
    assert out["andorra"]["dia_farmacia"] == "F. El Consell"
    assert out["pas_de_la_casa"]["farmacia"] == "F. de les Pistes"


def test_avui_missing_day_and_no_pas():
    out = farma.avui(MONTH, 1)  # day 1 absent, and no pas tram covers it
    assert out["andorra"] is None and out["pas_de_la_casa"] is None
    assert out["font"].endswith("?download=true")


def test_tool_available(tmp_path):
    data_dir = _write(tmp_path)
    out = tools.farmacia_guardia(today=date(2026, 11, 25), data_dir=data_dir)
    assert out["disponible"] is True
    assert out["andorra"]["nit_farmacia"] == "F. El Consell"
    assert out["pdf"].endswith("?download=true") and out["pagina"].startswith("https://")


def _offline(url):
    raise http.HttpError(f"HTTP 404 for {url}")


def test_tool_unavailable(tmp_path):
    out = tools.farmacia_guardia(today=date(2030, 1, 1), data_dir=str(tmp_path), fetch=_offline)
    assert out["disponible"] is False and "missatge" in out
    assert out["pdf"].endswith("farmacies_guardia_gener_2030?download=true")


def test_tool_reads_the_official_pdf_and_caches_it(tmp_path):
    from tests.test_farma_pdf import ROW_4, _wps_pdf

    calls = []

    def fetch(url):
        calls.append(url)
        return _wps_pdf([ROW_4])

    data_dir = str(tmp_path / "farma")  # created on first save
    out = tools.farmacia_guardia(today=date(2026, 12, 4), data_dir=data_dir, fetch=fetch)
    assert out["disponible"] is True and out["andorra"]["dia_farmacia"] == "F. Carroi"
    assert calls == [farma.pdf_url(2026, 12)]
    # second call is served from the cached JSON, without fetching again
    again = tools.farmacia_guardia(today=date(2026, 12, 4), data_dir=data_dir, fetch=_offline)
    assert again["andorra"] == out["andorra"]


def test_tool_unreadable_pdf_is_unavailable(tmp_path):
    out = tools.farmacia_guardia(
        today=date(2026, 12, 4), data_dir=str(tmp_path), fetch=lambda url: b"<html>404</html>"
    )
    assert out["disponible"] is False
    assert not (tmp_path / farma.data_file(2026, 12)).exists()  # nothing cached


def test_save_failure_is_not_fatal(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")  # a file where the data dir should be
    assert farma.save(str(blocker), MONTH) is False
    assert farma.save(str(tmp_path), MONTH) is True
    assert farma.load(str(tmp_path), 2026, 11) == MONTH


# --- match an on-duty pharmacy to its OSM point (for the map pin) ---

_OSM_PHARMACIES = [
    {"name": "Farmàcia de les Pistes", "lat": 42.5414, "lon": 1.7339},
    {"name": "Farmacia Carlemany", "lat": 42.5087, "lon": 1.5377},
    {"name": "Meritxell", "lat": 42.5076, "lon": 1.5208},
]


def test_name_tokens_drops_generics_and_accents():
    assert farma._name_tokens("F. de les Pistes") == {"pistes"}
    assert farma._name_tokens("Farmàcia El Consell") == {"consell"}
    assert farma._name_tokens("F. de les") == set()  # only generic words


def test_match_pharmacy_hit_miss_and_empty():
    # distinctive token "pistes" matches the OSM pharmacy
    hit = farma.match_pharmacy("F. de les Pistes", _OSM_PHARMACIES)
    assert hit is not None and hit["lat"] == 42.5414
    # "El Consell" is not mapped in OSM → no confident match, no guessed pin
    assert farma.match_pharmacy("F. El Consell", _OSM_PHARMACIES) is None
    # a name with no distinctive token never matches
    assert farma.match_pharmacy("Farmàcia de les", _OSM_PHARMACIES) is None
    # a candidate without a name is skipped safely
    assert farma.match_pharmacy("Pistes", [{"lat": 1, "lon": 2}]) is None
