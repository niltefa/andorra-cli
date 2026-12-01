"""Telecom & broadcast pack — Andorra Telecom services and radio frequencies.

Andorra Telecom is the national operator (mobile, fibre/Internet, TV, landline,
tourist eSIM). Its products are commercial and prices change, so this pack never
states prices — it links to the official site. Radio FM frequencies come from
station directories (not the regulator), so they are labelled **orientative**;
the public broadcaster is RTVA.

It also exposes Andorra Telecom's **live sports-TV schedule** (:func:`programacio_esportiva`),
served as JSON by the operator's public ``dxp-bff`` API: every match with its
competition, time, category and the channel(s) it airs on — including the "TV BAR"
channels that bars subscribe to. Nothing about the schedule is hardcoded.
"""
from __future__ import annotations

from ..core import http

#: Andorra Telecom's public sports-TV schedule API (backend-for-frontend).
API_ESPORTS = "https://nodserpd.andorratelecom.ad/dxp-bff/api/v1/sports-events"
#: Official human pages (for link-out).
PROGRAMACIO_ESPORTIVA_URL = "https://www.andorratelecom.ad/televisio/programacio-esportiva"
PARTITS_BARS_URL = "https://www.andorratelecom.ad/televisio/partits-bars"

#: Catalan category words → the API's English category key.
_CAT_ALIES: dict[str, str] = {
    "futbol": "football",
    "basquet": "basketball",
    "bàsquet": "basketball",
    "motor": "motorsport",
    "atletisme": "athletics",
    "rugbi": "rugby",
    "handbol": "handball",
    "ciclisme": "cycling",
    "boxa": "boxing",
    "hipica": "equestrian",
}


def _channels(raw: dict) -> list[dict]:
    out: list[dict] = []
    for channel in raw.get("channels") or []:
        nom = (channel.get("name") or "").strip()
        if nom:
            out.append({"nom": nom, "dial": channel.get("dial")})
    return out


def _event(raw: dict) -> dict:
    match = raw.get("match") or {}
    home = (match.get("home") or "").strip()
    away = (match.get("away") or "").strip()
    channels = _channels(raw)
    return {
        "titol": f"{home} - {away}" if away else home,
        "competicio": raw.get("competition"),
        "categoria": raw.get("category"),
        "data": raw.get("date"),
        "dia": raw.get("day"),
        "hora": raw.get("time"),
        "durada_min": raw.get("duration"),
        "canals": channels,
        "al_bar": any("bar" in (c["nom"] or "").lower() for c in channels),
    }


def parse_esports(payload) -> list[dict]:
    """Parse the sports-events API payload into normalized events (pure)."""
    if not isinstance(payload, list):
        return []
    return [
        _event(item)
        for item in payload
        if isinstance(item, dict) and (item.get("match") or {}).get("home")
    ]


def programacio_esportiva(
    *,
    categoria: str | None = None,
    query: str | None = None,
    nomes_bar: bool = False,
    limit: int = 80,
    client: http.HttpClient | None = None,
) -> list[dict]:
    """Andorra Telecom's live sports-TV schedule, filterable.

    *categoria* accepts Catalan words (futbol, bàsquet, motor…) or the API key;
    *query* matches a team or competition; *nomes_bar* keeps only matches on a
    "TV BAR" channel (the ones you'll find on at a bar).
    """
    client = client or http.default_client
    events = parse_esports(client.get_json(API_ESPORTS))
    if categoria:
        want = _CAT_ALIES.get(categoria.lower(), categoria.lower())
        events = [e for e in events if (e["categoria"] or "").lower() == want]
    if query:
        needle = query.lower()
        events = [
            e
            for e in events
            if needle in e["titol"].lower() or needle in (e["competicio"] or "").lower()
        ]
    if nomes_bar:
        events = [e for e in events if e["al_bar"]]
    return events[: max(0, limit)]

#: Andorra Telecom — the national operator. Links only, no commercial prices.
ANDORRA_TELECOM = {
    "web": "https://www.andorratelecom.ad",
    "serveis": [
        "Telefonia mòbil",
        "Fibra òptica / Internet",
        "Televisió",
        "Telefonia fixa",
        "Roaming internacional",
    ],
    "esim_turista": "https://www.esimandorra.ad",
    "nota": "Productes comercials amb preus que canvien sovint; consulta tarifes i paquets a la web oficial.",
}

#: Public broadcaster.
RTVA = {
    "nom": "Ràdio i Televisió d'Andorra (RTVA)",
    "web": "https://www.rtva.ad",
    "mitjans": "RNA (Ràdio Nacional d'Andorra), Andorra Música i Andorra Televisió (ATV).",
}

#: Radio stations with their FM dial. **Orientative** — from station directories,
#: not the regulator; frequencies vary by zone/repeater. Confirm at rtva.ad or the
#: station. (RNA and Andorra Música are the public RTVA stations.)
RADIOS: tuple[dict, ...] = (
    {"nom": "Ràdio Nacional d'Andorra (RNA)", "fm": "94.3", "tipus": "Pública (RTVA) · informació", "web": "https://www.rtva.ad"},
    {"nom": "Andorra Música", "fm": "97.0", "tipus": "Pública (RTVA) · música", "web": "https://www.rtva.ad"},
    {"nom": "Ràdio Valira", "fm": "93.3", "tipus": "Privada · generalista", "web": None},
    {"nom": "Ràdio 24 Andorra", "fm": "101.5", "tipus": "Privada", "web": None},
    {"nom": "FlaixBAC Andorra", "fm": "96.0", "tipus": "Música", "web": None},
    {"nom": "Pròxima FM", "fm": "89.5", "tipus": "Música", "web": None},
    {"nom": "Radio Principat", "fm": "107.5", "tipus": "Privada", "web": None},
)

RADIOS_NOTA = (
    "Freqüències FM orientatives (poden variar segons la zona i el repetidor); "
    "confirma-les a rtva.ad o a l'emissora. RNA i Andorra Música són les públiques (RTVA)."
)


def info() -> dict:
    """Andorra Telecom services, the tourist eSIM, the public broadcaster (RTVA) and the
    radio FM frequencies. Official links only; prices are never stated (commercial, they
    change); FM frequencies are orientative with the official source noted."""
    return {
        "andorra_telecom": dict(ANDORRA_TELECOM),
        "rtva": dict(RTVA),
        "radios": [dict(r) for r in RADIOS],
        "radios_nota": RADIOS_NOTA,
        "font": "Andorra Telecom · RTVA (enllaços oficials) · directoris d'emissores (FM orientatives)",
    }
