"""Population pack — Andorra's population by town and parish, 2003–2025.

Reads the Govern's open "Població 2010-2025" dataset (ArcGIS, via :mod:`estadistica`):
a clean yearly series per populated place. Lets you see current figures, trends and
the breakdown by parish — the granular data the World Bank headline can't give.
"""
from __future__ import annotations

from ..core import http
from . import estadistica

#: Population layer (service name URL-encoded: "Població" → "Poblaci%C3%B3").
LAYER = "https://sig.govern.ad/server/rest/services/Hosted/Poblaci%C3%B3_2010_2021/FeatureServer/0"
#: Years present in the dataset (pob_2003, then pob_2010 … pob_2025).
YEARS: tuple[int, ...] = (2003,) + tuple(range(2010, 2026))
LATEST = YEARS[-1]
#: The place-name field, written explicitly to avoid any NFC/NFD surprise ("població").
NAME_FIELD = "població"


def _series(attrs: dict) -> dict:
    out = {}
    for year in YEARS:
        value = attrs.get(f"pob_{year}")
        if value is not None:
            out[year] = value
    return out


def parse(rows: list[dict]) -> list[dict]:
    """Turn raw attribute rows into {poblacio, parroquia, serie, actual} dicts."""
    out: list[dict] = []
    for attrs in rows:
        name = (attrs.get(NAME_FIELD) or "").strip()
        if not name:
            continue
        out.append(
            {
                "poblacio": name,
                "parroquia": (attrs.get("parroquia") or "").strip(),
                "serie": _series(attrs),
                "actual": attrs.get(f"pob_{LATEST}"),
            }
        )
    return out


def poblacions(*, client: http.HttpClient | None = None, limit: int = 250) -> list[dict]:
    """Every populated place with its yearly series, sorted by current population."""
    rows = estadistica.records(LAYER, client=client, limit=limit)
    data = parse(rows)
    data.sort(key=lambda d: d["actual"] or 0, reverse=True)
    return data


def per_parroquia(*, client: http.HttpClient | None = None, limit: int = 250) -> list[dict]:
    """Current population aggregated by parish, largest first."""
    totals: dict[str, int] = {}
    for place in poblacions(client=client, limit=limit):
        parish = place["parroquia"] or "—"
        totals[parish] = totals.get(parish, 0) + (place["actual"] or 0)
    return [
        {"parroquia": parish, f"poblacio_{LATEST}": total}
        for parish, total in sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    ]
