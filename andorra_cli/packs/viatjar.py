"""Interurban & international travel pack — getting in and out of Andorra.

Andorra has no airport and no railway, so leaving the country means a bus to a
Barcelona/Toulouse hub, or the small Andorra–La Seu d'Urgell airport nearby. This
pack is honest link-out: real operators and airports with their official booking
sites. It never invents a price or a timetable — those change, so each entry
points at the operator's own site; the few approximate bus durations are marked.

(For the *free urban* bus network inside Andorra, use the real-time bus tools —
``moute`` / ``transport`` — not this pack.)

For the **requirements to travel abroad** (passport, visas, traveller registry,
recommendations), :func:`requisits` reads the official consular portal *live* and
returns the current official resource links — nothing about requirements is
hardcoded here, so it never goes stale.
"""
from __future__ import annotations

import html
import re

from ..core import http

#: Official thematic portal "Viatjar a l'estranger" (Ministeri d'Afers Exteriors).
PORTAL_ESTRANGER = (
    "https://www.govern.ad/ca/tematiques/turisme-i-viatges/viatjar-a-l-estranger"
)

_A_RE = re.compile(r'<a[^>]+href="\s*([^"]+?)\s*"[^>]*>(.*?)</a>', re.S)
_TAG_RE = re.compile(r"<[^>]+>")


def _abs_url(url: str) -> str:
    """Make a govern.ad link absolute (hrefs may be root-relative)."""
    url = url.strip()
    return "https://www.govern.ad" + url if url.startswith("/") else url


def parse_resources(payload: bytes) -> list[dict]:
    """Extract the portal's official sub-resources (``titol`` + ``url``), deduped.

    Pure function: keeps only links under the ``viatjar-a-l-estranger`` portal
    path, so navigation chrome and unrelated links are dropped.
    """
    text = payload.decode("utf-8", errors="replace")
    seen: set[str] = set()
    out: list[dict] = []
    for match in _A_RE.finditer(text):
        url = match.group(1)
        if "/viatjar-a-l-estranger/" not in url:
            continue
        titol = " ".join(html.unescape(_TAG_RE.sub(" ", match.group(2))).split())
        if not titol or len(titol) > 80:
            continue
        # Normalize to an absolute URL *before* de-duping, so the mobile (relative)
        # and desktop (absolute) copies of the same link collapse to one.
        absolute = _abs_url(url)
        key = absolute.split("?")[0].rstrip("/")
        if key in seen:
            continue
        seen.add(key)
        out.append({"titol": titol, "url": absolute})
    return out


def requisits(*, client: http.HttpClient | None = None) -> dict:
    """Official requirements/recommendations to travel abroad, fetched live.

    Reads the Ministeri d'Afers Exteriors portal and returns its current resource
    links (passport, visas, traveller registry, recommendations…). Never invents
    a requirement; if the portal is unreachable, ``recursos`` is empty.
    """
    client = client or http.default_client
    try:
        recursos = parse_resources(client.get(PORTAL_ESTRANGER))
    except http.HttpError:
        recursos = []
    return {
        "context": (
            "Requisits i recomanacions oficials per viatjar fora d'Andorra, del "
            "Ministeri d'Afers Exteriors (passaport, visats, registre de viatgers…)."
        ),
        "portal": PORTAL_ESTRANGER,
        "recursos": recursos,
        "font": "Govern d'Andorra · Ministeri d'Afers Exteriors (recuperat en viu)",
        "nota": (
            "Enllaços oficials recuperats en directe; obre cada recurs per als "
            "requisits concrets. No invento requisits ni documentació."
        ),
    }

#: The operator for international coach routes out of Andorra (official booking).
ANDBUS = {
    "nom": "Andbus (Andorra by Bus)",
    "web": "https://www.andbus.net",
    "web_alt": "https://andorrabybus.com",
    "destinacions": [
        "Barcelona (centre i estació d'autobusos)",
        "Barcelona · aeroport El Prat (BCN), terminals T1 i T2",
        "Lleida",
        "Tolosa de Llenguadoc (Toulouse) i el seu aeroport (TLS)",
    ],
    "nota": "Reserva, horaris i parades exactes a la web oficial; preus i freqüències canvien.",
}

#: The nearest airport — in Spain, ~20 km from the border.
AEROPORT_ANDORRA = {
    "nom": "Aeroport Andorra–La Seu d'Urgell (LEU)",
    "ubicacio": "Alt Urgell, ~20 km de la frontera andorrana",
    "gestor": "Aeroports de Catalunya (Generalitat de Catalunya)",
    "gestor_web": "https://aeroports.gencat.cat",
    "operador_vols": "Chalair",
    "reserva": "https://www.chalair.eu",
    "destinacions": [
        "Madrid, Palma i París-Orly (tot l'any, des del gener del 2027)",
        "Niça i Lió (previst per a l'estiu del 2027)",
        "Nantes (previst per a l'hivern 2027-28)",
    ],
    "nota": "Vols operats per Chalair des del gener del 2027; confirma calendari i preus a l'operador. No invento preus.",
}

#: Major airports residents actually fly from, and how to reach each.
AEROPORTS_PROPERS = [
    {
        "nom": "Barcelona–El Prat (BCN)",
        "pais": "Espanya",
        "web": "https://www.aena.es",
        "com_arribar": "Bus directe Andbus fins a l'aeroport (~3 h 30, aproximat)",
    },
    {
        "nom": "Tolosa-Blagnac (TLS)",
        "pais": "França",
        "web": "https://www.toulouse.aeroport.fr",
        "com_arribar": "Bus Andbus a Tolosa (~3 h, aproximat)",
    },
    {
        "nom": "Andorra–La Seu d'Urgell (LEU)",
        "pais": "Espanya",
        "web": "https://aeroports.gencat.cat",
        "com_arribar": "El més proper (~40 min en cotxe); vols Chalair des del 2027",
    },
]

FONT = "Operadors oficials: Andbus, Chalair, Aena, Aeroports de Catalunya"


def info() -> dict:
    """Interurban/international travel out of Andorra (buses + airports), link-out."""
    return {
        "context": (
            "Andorra no té aeroport ni tren propis: per sortir del país es fa bus "
            "a un hub (Barcelona o Tolosa) o s'usa l'aeroport proper de la Seu."
        ),
        "bus": ANDBUS,
        "aeroport_andorra": AEROPORT_ANDORRA,
        "aeroports_propers": AEROPORTS_PROPERS,
        "nota": (
            "Enllaços oficials; mai invento preus ni horaris (canvien) — reserva a "
            "l'operador. Per al bus urbà gratuït dins d'Andorra, usa les tools de bus."
        ),
        "font": FONT,
    }
