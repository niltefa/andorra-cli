"""Farmàcies de guàrdia — Andorra's on-duty (emergency) pharmacies.

The Govern publishes the on-duty roster as one PDF per month
(``farmacies_guardia_<mes>_<any>``). :mod:`.farma_pdf` turns that PDF into a small
JSON file, cached per month; this pack reads that JSON and
answers *which pharmacy is on duty today* (day shift 9:30→22 and night shift
22→9:30), plus the separate Pas de la Casa roster.

When the month's JSON is not available the caller still gets the authoritative
PDF link, so the answer is always honest — never invented.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata

#: Generic words to drop before matching an on-duty pharmacy name to an OSM one.
_MATCH_STOP: frozenset[str] = frozenset(
    {"f", "farmacia", "farmacies", "de", "del", "la", "les", "el", "l", "d", "i"}
)


def _name_tokens(name: str) -> set[str]:
    """Distinctive lower-case, accent-free tokens of a pharmacy name."""
    folded = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    return {
        tok
        for tok in re.split(r"[^a-z0-9]+", folded.lower())
        if tok and tok not in _MATCH_STOP
    }


def match_pharmacy(name: str, pharmacies: list[dict]) -> dict | None:
    """The OSM pharmacy whose name shares a distinctive token with *name*, else None.

    *pharmacies* are dicts with at least ``name``. Matching is conservative (a
    shared non-generic token), so we only ever place a pin on a confident match and
    never guess coordinates for an unmapped pharmacy.
    """
    want = _name_tokens(name or "")
    if not want:
        return None
    for pharmacy in pharmacies:
        if _name_tokens(pharmacy.get("name") or "") & want:
            return pharmacy
    return None

#: Catalan month names, as they appear in the PDF's document id.
MESOS = (
    "gener", "febrer", "març", "abril", "maig", "juny",
    "juliol", "agost", "setembre", "octubre", "novembre", "desembre",
)

#: The official landing page (human-readable, always current).
PAGE = (
    "https://www.govern.ad/ca/tematiques/salut/"
    "assistencia-sanitaria/farmacies-de-guardia"
)


def pdf_url(year: int, month: int) -> str:
    """The stable URL of the official monthly roster PDF for *year*/*month*."""
    return (
        "https://www.govern.ad/documents/d/guest/"
        f"farmacies_guardia_{MESOS[month - 1]}_{year}?download=true"
    )


def data_file(year: int, month: int) -> str:
    """The cached JSON file name for *year*/*month*."""
    return f"guardia_{year}_{month:02d}.json"


def load(data_dir: str, year: int, month: int, *, opener=open) -> dict | None:
    """Load the parsed roster for *year*/*month*, or ``None`` if absent/invalid."""
    path = os.path.join(data_dir, data_file(year, month))
    try:
        with opener(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (FileNotFoundError, OSError, ValueError):
        return None


def save(data_dir: str, data: dict) -> bool:
    """Cache a parsed month as JSON for later calls; ``False`` if it can't be written."""
    path = os.path.join(data_dir, data_file(data["any"], data["mes"]))
    try:
        os.makedirs(data_dir, exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=1)
    except OSError:
        return False
    return True


def _pas_for_day(data: dict, day: int) -> dict | None:
    """The Pas de la Casa tram covering *day*, if any."""
    for tram in data.get("pas", []):
        if tram.get("dia_ini", 0) <= day <= tram.get("dia_fi", -1):
            return tram
    return None


def avui(data: dict, day: int) -> dict:
    """The on-duty roster for *day* (1..31) from a loaded month dict.

    ``andorra`` is the parish roster entry (day & night pharmacy + address) or
    ``None`` if the day is missing; ``pas_de_la_casa`` is that village's tram.
    """
    dia = (data.get("dies") or {}).get(str(day))
    return {
        "dia": day,
        "mes": data.get("mes"),
        "any": data.get("any"),
        "andorra": dia,
        "pas_de_la_casa": _pas_for_day(data, day),
        "font": data.get("font"),
    }
