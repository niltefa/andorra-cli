"""Comuns pack — the 7 parish councils (local administration).

Andorra's local administration is run by the **comuns** (one per parish). A
resident does a large part of their paperwork here: cens/padró, foc i lloc,
impostos comunals, permisos d'obra, etc. This pack is a curated directory of the
seven comuns with their **verified** official website, online-procedures (seu
electrònica) link, switchboard phone and postal address — the national Seu
Electrònica (:mod:`gestions`) only covers Govern procedures, not comunal ones.

Everything here is a verified official link/contact (read from each comú's own
site); coordinates are approximate point lookups for the comú building. Nothing
is invented — where a comú exposes no distinct online-procedures URL, ``seu`` is
``None`` and the resident is sent to the comú's website.
"""
from __future__ import annotations

import html
import re
import unicodedata

from ..core import http

#: The seven comuns, with verified official data (web/seu checked to resolve).
COMUNS: tuple[dict, ...] = (
    {
        "parroquia": "Andorra la Vella",
        "web": "https://www.andorralavella.ad/",
        "seu": "https://seu.andorralavella.ad/",
        "telefon": "+376 730 000",
        "adreca": "Plaça Príncep Benlloch, 1, AD500 Andorra la Vella",
        "coords": (42.5075, 1.5211),
        "alies": ("andorra la vella",),
    },
    {
        "parroquia": "Canillo",
        "web": "https://www.canillo.ad/",
        "seu": "https://www.canillo.ad/tramits",
        "telefon": "+376 751 036",
        "adreca": "Plaça Carlemany, 4 (Edifici Telecabina), AD100 Canillo",
        "coords": (42.5668, 1.5985),
        "alies": ("canillo",),
    },
    {
        "parroquia": "Encamp",
        "web": "https://www.comuencamp.ad/",
        "seu": "https://www.comuencamp.ad/tramits-i-seu-electronica/seu-electronica",
        "telefon": "+376 873 200",
        "adreca": "Plaça dels Arínsols, s/n, AD200 Encamp",
        "coords": (42.5363, 1.5836),
        "alies": ("encamp", "pas de la casa"),
        "ecityclic": "https://tramits.comuencamp.ad/Ciutadania/",
    },
    {
        "parroquia": "La Massana",
        "web": "https://www.lamassana.ad/",
        "seu": None,
        "telefon": "+376 736 900",
        "adreca": "Avinguda Sant Antoni, 29, AD400 La Massana",
        "coords": (42.5449, 1.5147),
        "alies": ("la massana", "massana"),
    },
    {
        "parroquia": "Ordino",
        "web": "https://www.ordino.ad/",
        "seu": "https://tramits.ordino.ad/",
        "telefon": "+376 878 100",
        "adreca": "La Placeta, 1, AD300 Ordino",
        "coords": (42.5558, 1.5333),
        "alies": ("ordino",),
        "ecityclic": "https://tramits.ordino.ad/Ciutadania/",
    },
    {
        "parroquia": "Escaldes-Engordany",
        "web": "https://www.e-e.ad/",
        "seu": "https://tramitsee.e-e.ad/",
        "telefon": "+376 890 890",
        "adreca": "Parc de la Mola, 6, AD700 Escaldes-Engordany",
        "coords": (42.5095, 1.5345),
        "alies": ("escaldes-engordany", "escaldes", "engordany"),
    },
    {
        "parroquia": "Sant Julià de Lòria",
        "web": "https://www.comusantjulia.ad/",
        "seu": "https://www.comusantjulia.ad/ca/lauredia-practica/tramits-administratius/",
        "telefon": "+376 871 700",
        "adreca": "Avinguda Rocafort, 21-23 (Edifici El Molí), AD600 Sant Julià de Lòria",
        "coords": (42.4639, 1.4920),
        "alies": ("sant julia de loria", "sant julia", "lauredia"),
    },
)

FONT = "Comuns d'Andorra (webs oficials)"


def _norm(text: str) -> str:
    """Accent-insensitive, lowercase, alphanumeric-collapsed key for matching."""
    stripped = unicodedata.normalize("NFKD", text or "")
    stripped = stripped.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", " ", stripped).strip()


def _public(entry: dict) -> dict:
    """Public shape of a comú (drops matching aliases, splits coords)."""
    lat, lon = entry["coords"]
    return {
        "parroquia": entry["parroquia"],
        "web": entry["web"],
        "seu": entry["seu"],
        "telefon": entry["telefon"],
        "adreca": entry["adreca"],
        "lat": lat,
        "lon": lon,
    }


def comuns() -> list[dict]:
    """All seven comuns with their verified official data."""
    return [_public(c) for c in COMUNS]


def _match(parroquia: str) -> dict | None:
    """The raw comú entry matching a parish name (accent/alias tolerant)."""
    query = _norm(parroquia)
    if not query:
        return None
    for entry in COMUNS:
        keys = [_norm(entry["parroquia"]), *(_norm(a) for a in entry["alies"])]
        if query in keys:
            return entry
    for entry in COMUNS:
        keys = [_norm(entry["parroquia"]), *(_norm(a) for a in entry["alies"])]
        if any(query in key or key in query for key in keys):
            return entry
    return None


def comu(parroquia: str) -> dict | None:
    """The comú matching a parish name (accent/alias tolerant), or ``None``."""
    entry = _match(parroquia)
    return _public(entry) if entry else None


#: Matches a tràmit link in an ecityclic catalogue page (single or double quotes).
_TRAMIT_RE = re.compile(
    r"href=['\"](DetallTramit\.aspx\?[^'\"]*?IdTramit=(\d+)[^'\"]*)['\"][^>]*>(.*?)</a>",
    re.S | re.I,
)
_TAG_RE = re.compile(r"<[^>]+>")


def parse_tramits(payload: bytes, base: str) -> list[dict]:
    """Parse an ecityclic ``TramitsTemes.aspx`` page into ``{id, titol, url}`` (pure)."""
    text = payload.decode("utf-8", errors="replace")
    seen: set[str] = set()
    out: list[dict] = []
    for match in _TRAMIT_RE.finditer(text):
        href, ident, inner = match.group(1), match.group(2), match.group(3)
        if ident in seen:
            continue
        titol = " ".join(html.unescape(_TAG_RE.sub(" ", inner)).split())
        if not titol:
            continue
        seen.add(ident)
        out.append({"id": ident, "titol": titol, "url": base + href})
    return out


def tramits(
    parroquia: str,
    *,
    query: str | None = None,
    client: http.HttpClient | None = None,
) -> dict | None:
    """Live catalogue of a comú's online procedures (tràmits), or ``None`` if unknown.

    For a comú on the ecityclic platform (e.g. Encamp, Ordino) this reads the
    official seu-electrònica catalogue live. For the others — no accessible online
    catalogue — it returns an empty list and sends the resident to the comú's seu.
    """
    entry = _match(parroquia)
    if entry is None:
        return None
    public = _public(entry)
    base = entry.get("ecityclic")
    if not base:
        return {
            "parroquia": entry["parroquia"],
            "tramits": [],
            "total": 0,
            "seu": public["seu"] or public["web"],
            "nota": "Aquest comú no publica el catàleg de tràmits en un format accessible; vés a la seva seu electrònica.",
            "font": "Comuns d'Andorra (webs oficials)",
        }
    client = client or http.default_client
    try:
        data = client.get(base + "TramitsTemes.aspx")
    except http.HttpError:
        # The live catalogue is unreachable: distinguish it from a genuine empty
        # list by flagging it and sending the resident to the official seu.
        return {
            "parroquia": entry["parroquia"],
            "tramits": [],
            "total": 0,
            "disponible": False,
            "seu": public["seu"] or public["web"],
            "nota": (
                "No he pogut recuperar el catàleg de tràmits del comú en viu ara mateix; "
                "vés a la seva seu electrònica."
            ),
            "font": f"Seu electrònica del Comú d'{entry['parroquia']} (ecityclic), en viu",
        }
    rows = parse_tramits(data, base)
    if query:
        needle = query.lower()
        rows = [t for t in rows if needle in t["titol"].lower()]
    return {
        "parroquia": entry["parroquia"],
        "tramits": rows,
        "total": len(rows),
        "disponible": True,
        "seu": public["seu"] or public["web"],
        "font": f"Seu electrònica del Comú d'{entry['parroquia']} (ecityclic), en viu",
    }
