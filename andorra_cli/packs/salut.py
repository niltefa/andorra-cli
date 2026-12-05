"""Salut pack — Andorra's public health system, for the resident.

A curated, honest directory of OFFICIAL health resources: the urgent-care line, the
hospital, and the verified official links (:func:`info`). Two live directories back
it up — :func:`centres` maps health facilities from OpenStreetMap (community data),
and :func:`centres_oficials` lists the **official** primary-care centres (CAP) and
the hospital from the government mobility feed, with their published address, phone,
e-mail and opening hours — so the authoritative centre data no longer needs
inventing. The on-duty pharmacy has its own live tool (:func:`farmacia_guardia`).
"""
from __future__ import annotations

import html as _html
import re

from ..core import http
from . import roads

#: OSM amenities that make up Andorra's health-facility map.
CENTRE_KINDS: tuple[str, ...] = ("hospital", "clinic", "doctors")

#: Urgent care. 116 is the official medical permanence/continued-care line; 112 is
#: the general emergency number (also in :mod:`serveis`).
URGENCIES: tuple[dict, ...] = (
    {"numero": "116", "descripcio": "Atenció mèdica permanent i continuada (permanències)"},
    {"numero": "112", "descripcio": "Emergències (número únic europeu)"},
)

#: The hospital — public fact (no phone/address invented; details on the SAAS site).
HOSPITAL = {
    "nom": "Hospital Nostra Senyora de Meritxell",
    "parroquia": "Escaldes-Engordany",
    "web": "https://www.saas.ad/",
}

#: Verified official resources (govern.ad health theme + SAAS + CASS).
RECURSOS: tuple[dict, ...] = (
    {"tema": "SAAS · Servei Andorrà d'Atenció Sanitària", "url": "https://www.saas.ad/"},
    {"tema": "Assistència sanitària", "url": "https://www.govern.ad/ca/tematiques/salut/assistencia-sanitaria"},
    {"tema": "Centres, serveis i establiments sanitaris", "url": "https://www.govern.ad/ca/tematiques/salut/assistencia-sanitaria/centres-serveis-i-establiments-sanitaris"},
    {"tema": "Atenció mèdica permanent i continuada (116)", "url": "https://www.govern.ad/ca/tematiques/salut/assistencia-sanitaria/atencio-medica-permanent-i-continuada-116"},
    {"tema": "Farmàcies de guàrdia", "url": "https://www.govern.ad/ca/tematiques/salut/assistencia-sanitaria/farmacies-de-guardia"},
    {"tema": "Metge referent", "url": "https://www.govern.ad/ca/tematiques/salut/metge-referent"},
    {"tema": "Salut mental i addiccions", "url": "https://www.govern.ad/ca/tematiques/salut/salut-mental-i-addiccions"},
    {"tema": "CASS · reembossament i targeta sanitària", "url": "https://www.cass.ad/"},
)

FONT = "Govern d'Andorra · Salut / SAAS (webs oficials)"


def centres(*, client: http.HttpClient | None = None) -> dict:
    """Live directory of Andorra's health facilities, from OpenStreetMap.

    Hospitals, clinics and doctors' offices fetched on demand (not hardcoded). A
    kind whose Overpass query fails is skipped, never fatal; duplicates across
    kinds are collapsed. Coordinates/phones are community data — confirm hours at
    the centre; for urgent care use the numbers in :func:`info`.
    """
    from . import places

    rows: list[dict] = []
    seen: set[tuple] = set()
    fallats = 0
    for kind in CENTRE_KINDS:
        try:
            found = places.search(kind=kind, limit=40, client=client)
        except http.HttpError:
            fallats += 1
            continue
        for place in found:
            key = (place.name, place.lat, place.lon)
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                {
                    "nom": place.name,
                    "tipus": kind,
                    "parroquia": place.parish,
                    "adreca": place.address,
                    "telefon": place.phone,
                    "lat": place.lat,
                    "lon": place.lon,
                }
            )
    if fallats == len(CENTRE_KINDS):
        # Every Overpass query failed: not "no health centres", but "couldn't ask".
        return {
            "centres": [],
            "total": 0,
            "disponible": False,
            "font": "OpenStreetMap (ODbL), recuperat en viu",
            "nota": (
                "No he pogut recuperar el mapa de centres sanitaris (OSM) ara mateix. "
                "Fes servir salut_andorra per a les urgències (112/116) i els enllaços "
                "oficials, o salut_centres_oficials per a la llista oficial de CAP i l'hospital."
            ),
        }
    return {
        "centres": rows,
        "total": len(rows),
        "disponible": True,
        "font": "OpenStreetMap (ODbL), recuperat en viu",
        "nota": (
            "Centres sanitaris d'OSM (dades comunitàries). Per urgències (112/116) i "
            "els enllaços oficials fes servir salut_andorra; confirma horaris al centre."
        ),
    }


# ------------------------------------------- official CAP + hospital directory ---
#: Mobility-API category ids for health points of interest.
_HOSPITAL_CAT = 1
_CAP_CAT = 4

_TAG_RE = re.compile(r"<[^>]+>")
_TEL_RE = re.compile(r"TEL\.?\s*:\s*([0-9][0-9\s]{4,})", re.IGNORECASE)
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")


def _flatten(text: str) -> list[str]:
    """A point's HTML text as clean, non-empty lines (tags/entities resolved)."""
    raw = text or ""
    raw = re.sub(r"<\s*br\s*/?>", "\n", raw, flags=re.IGNORECASE)
    raw = re.sub(r"</?\s*p[^>]*>", "\n", raw, flags=re.IGNORECASE)
    raw = _html.unescape(_TAG_RE.sub(" ", raw))
    lines = []
    for line in raw.split("\n"):
        clean = re.sub(r"\s+", " ", line).strip()
        if clean:
            lines.append(clean)
    return lines


def _telefon(lines: list[str]) -> str | None:
    for line in lines:
        match = _TEL_RE.search(line)
        if match:
            return re.sub(r"\s+", " ", match.group(1)).strip()
    return None


def _email(lines: list[str]) -> str | None:
    for line in lines:
        match = _EMAIL_RE.search(line)
        if match:
            return match.group(0)
    return None


def _adreca(lines: list[str]) -> str | None:
    for line in lines:
        low = line.lower()
        if low.startswith(("tel", "correu", "horari")):
            continue
        return line
    return None


def _horari(lines: list[str]) -> str | None:
    captured: list[str] = []
    capturing = False
    for line in lines:
        if line.lower().startswith("horari setmanal"):
            capturing = True
        if capturing:
            captured.append(line)
    return " · ".join(captured) if captured else None


def parse_centres_oficials(points: list[roads.Point]) -> list[dict]:
    """Parse health :class:`roads.Point` objects into official-centre dicts (pure).

    Each item is ``{nom, tipus, adreca, telefon, email, horari, lat, lon}``; the
    hospital sorts first, then CAPs by name. Fields come from the published text.
    """
    rows: list[dict] = []
    for point in points:
        lines = _flatten(point.text)
        rows.append(
            {
                "nom": point.title,
                "tipus": "Hospital" if point.category_id == _HOSPITAL_CAT else "CAP",
                "adreca": _adreca(lines),
                "telefon": _telefon(lines),
                "email": _email(lines),
                "horari": _horari(lines),
                "lat": point.lat,
                "lon": point.lon,
            }
        )
    rows.sort(key=lambda r: (r["tipus"] != "Hospital", r["nom"].lower()))
    return rows


def centres_oficials(
    *, query: str | None = None, client: http.HttpClient | None = None
) -> dict:
    """Official primary-care centres (CAP) and the hospital, from the government feed.

    Unlike :func:`centres` (OpenStreetMap), this is the authoritative SAAS list with
    each centre's published address, phone, e-mail and opening hours. Optional *query*
    filters by name or address (e.g. ``"encamp"``).
    """
    points = roads.points(client=client)
    health = [p for p in points if p.category_id in (_HOSPITAL_CAT, _CAP_CAT)]
    rows = parse_centres_oficials(health)
    if query:
        needle = query.lower()
        rows = [
            r for r in rows
            if needle in r["nom"].lower() or (r["adreca"] and needle in r["adreca"].lower())
        ]
    return {
        "centres": rows,
        "total": len(rows),
        "font": "Govern d'Andorra · mobilitat / SAAS (centres sanitaris oficials)",
        "nota": (
            "Llista OFICIAL dels centres d'atenció primària (CAP) i l'hospital, amb "
            "adreça, telèfon, correu i horari publicats. Per urgències 112/116 i els "
            "enllaços oficials fes servir salut_andorra."
        ),
    }


def info() -> dict:
    """Official health resources for the resident: urgent-care numbers, the hospital
    and the verified official links (no invented phone numbers or addresses)."""
    return {
        "urgencies": [dict(u) for u in URGENCIES],
        "hospital": dict(HOSPITAL),
        "recursos": [dict(r) for r in RECURSOS],
        "nota": (
            "Per a la farmàcia de guàrdia d'avui fes servir farmacia_guardia. "
            "Els detalls de centres i horaris són a les webs oficials."
        ),
        "font": FONT,
    }
