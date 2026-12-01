"""Wikiloc pack — deep links to Andorra's GPS trail routes on Wikiloc.

Wikiloc has **no open API** and blocks automated fetching, so this pack cannot
read its listings live. What it *can* do reliably is build the stable public
listing URLs (``wikiloc.com/trails/<activity>/andorra``) for every outdoor
activity, so a user jumps straight to thousands of community GPS tracks, filtered
by what they want to do. The links never go stale (Wikiloc updates behind them).

For **official, machine-readable** route data that tools can read live (named GR
trails with length, elevation and difficulty, plus mountain refuges), use the
``muntanya`` pack (``camins_gr`` / ``refugis``, from the Govern's GIS). This pack
points there, so the user always has both: community tracks and official data.
"""
from __future__ import annotations

BASE = "https://www.wikiloc.com/trails"
ALL_URL = "https://www.wikiloc.com/trails/andorra"

#: key → (Wikiloc activity slug, Catalan label). Comprehensive outdoor coverage.
ACTIVITATS: dict[str, tuple[str, str]] = {
    "senderisme": ("hiking", "Senderisme"),
    "passejada": ("walking", "Passejada"),
    "trail": ("trail-running", "Trail running"),
    "cursa": ("running", "Running"),
    "btt": ("mountain-biking", "BTT / bicicleta de muntanya"),
    "bici": ("cycling", "Ciclisme de carretera"),
    "raquetes": ("snowshoeing", "Raquetes de neu"),
    "esqui_muntanya": ("ski-touring", "Esquí de muntanya"),
    "esqui_nordic": ("cross-country-skiing", "Esquí nòrdic / de fons"),
    "via_ferrata": ("via-ferrata", "Via ferrada"),
    "escalada": ("mountaineering", "Alpinisme / escalada"),
    "cavall": ("horseback-riding", "Rutes a cavall"),
    "4x4": ("motorcycling-enduro-off-road", "Moto / 4x4 tot terreny"),
}

#: Where to get official, live, machine-readable route data instead of links.
FONT_OFICIAL = {
    "camins_gr": "Camins GR/GRP/HRP oficials amb llargada, desnivell i dificultat (GIS del Govern).",
    "refugis": "Refugis de muntanya amb altitud, places i coordenades (GIS del Govern).",
}


def rutes(activitat: str = "senderisme") -> dict:
    """Return the Wikiloc links for an activity in Andorra (falls back to hiking)."""
    slug, label = ACTIVITATS.get(activitat, ACTIVITATS["senderisme"])
    return {
        "activitat": label,
        "url": f"{BASE}/{slug}/andorra",
        "totes_les_activitats": ALL_URL,
        "nota": (
            "Enllaços a pistes GPS de la comunitat (Wikiloc no té API pública). Per a "
            "rutes OFICIALS amb dades (llargada/desnivell/dificultat) usa camins_gr."
        ),
        "dades_oficials": FONT_OFICIAL,
    }


def activitats() -> list[dict]:
    """List every supported activity with its Wikiloc Andorra link."""
    return [
        {"key": key, "label": label, "url": f"{BASE}/{slug}/andorra"}
        for key, (slug, label) in ACTIVITATS.items()
    ]
