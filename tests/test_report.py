from __future__ import annotations

from andorra_cli import report
from andorra_cli.docs import DocStore

PARR = [{"parroquia": "Andorra la Vella", "poblacio_2025": 24836},
        {"parroquia": "Canillo", "poblacio_2025": 6457}]
POBL = [{"serie": {2003: 1000, 2025: 1500}}, {"serie": {2003: 500, 2025: 700, 2026: None}}]
INDIC = [{"label": "PIB", "value": 3.5e9, "unit": "US$", "year": "2024"}]
REFS = [{"nom": "Alt", "altitud": 2400, "tipus": "no guardat"},
        {"nom": "Baix", "altitud": 1900, "tipus": "guardat"},
        {"nom": "Sense alt", "altitud": None, "tipus": "x"}]
FEST = [{"data": "2026-12-25", "nom": "Nadal"}]


def test_fmt():
    assert report._fmt(24836) == "24.836"
    assert report._fmt(None) == "—"
    assert report._fmt("x") == "x"


def test_total_serie():
    serie = report.total_serie(POBL)
    assert serie == {2003: 1500, 2025: 2200}  # None skipped, summed, sorted


def test_md_builders_with_data():
    assert "pie showData" in report.md_poblacio(PARR) and "24.836" in report.md_poblacio(PARR)
    evo = report.md_evolucio({2003: 1500, 2025: 2200})
    assert "xychart-beta" in evo and "[2003, 2025]" in evo and "2.200" in evo
    assert "PIB" in report.md_macro(INDIC)
    mun = report.md_muntanya(REFS)
    assert "3 refugis" in mun and "Alt" in mun and "2.400 m" in mun
    assert "Nadal" in report.md_festius(FEST)


def test_md_builders_empty_and_edges():
    assert report.md_poblacio([]).startswith("_Sense")
    assert report.md_evolucio({}).startswith("_Sense")
    assert report.md_macro([]).startswith("_Sense")
    assert report.md_festius([]).startswith("_Sense")
    assert report.md_muntanya([]).startswith("_Sense")
    # refuges present but none with altitude -> header only, no "més alts" list
    only = report.md_muntanya([{"nom": "x", "altitud": None}])
    assert "1 refugis" in only and "més alts" not in only


def test_build(tmp_path):
    store = DocStore(str(tmp_path))
    data = {"parroquies": PARR, "poblacions": POBL, "indicators": INDIC, "refugis": REFS, "festius": FEST}
    out = report.build(data, store=store)
    assert out["title"] == "Radiografia d'Andorra" and out["url"].endswith("/d/" + out["id"])
    doc = store.get(out["id"])
    assert len(doc.sections) == 5
    md = doc.markdown()
    assert "Població per parròquia" in md and "xychart-beta" in md and "Nadal" in md


def test_find_place():
    assert report.find_place(POBL, "") is None
    places = [{"poblacio": "Aixirivall", "serie": {}}, {"poblacio": "El Vilar", "serie": {}}]
    assert report.find_place(places, "vila")["poblacio"] == "El Vilar"
    assert report.find_place(places, "zzz") is None


def test_md_poble():
    place = {"poblacio": "Encamp", "parroquia": "Encamp", "serie": {2003: 1000, 2025: 1500}}
    md = report.md_poble(place)
    assert "xychart-beta" in md and "Encamp" in md and "+50.0%" in md and "1.000 → 1.500" in md
    assert report.md_poble({"poblacio": "X", "serie": {}}).endswith("_Sense sèrie temporal._")


def test_md_comparar():
    places = [
        {"poblacio": "Encamp", "serie": {2003: 11000, 2025: 13520}, "actual": 13520},
        {"poblacio": "Canillo", "serie": {}, "actual": 6457},
        {"poblacio": "Sense", "serie": {}},
    ]
    md = report.md_comparar(places)
    assert "xychart-beta" in md and "bar [13520, 6457, 0]" in md
    assert "Encamp" in md and "+22.9%" in md and "| Sense | — | — | — |" in md
    assert report.md_comparar([]).startswith("_Sense")


def test_current_helper():
    assert report._current({"actual": 42}) == 42
    assert report._current({"serie": {2003: 10, 2025: 99}}) == 99
    assert report._current({}) == 0


def test_ranking_creixement():
    pobl = [
        {"poblacio": "Puja", "serie": {2003: 100, 2025: 200}},   # +100%
        {"poblacio": "Baixa", "serie": {2003: 100, 2025: 80}},   # -20%
        {"poblacio": "Curt", "serie": {2003: 100}},              # <2 -> skip
        {"poblacio": "Zero", "serie": {2003: 0, 2025: 50}},      # first 0 -> skip
    ]
    top = report.ranking_creixement(pobl, n=10, creix=True)
    assert [r["poblacio"] for r in top] == ["Puja", "Baixa"] and top[0]["pct"] == 100.0
    bottom = report.ranking_creixement(pobl, n=1, creix=False)
    assert bottom[0]["poblacio"] == "Baixa" and bottom[0]["pct"] == -20.0
