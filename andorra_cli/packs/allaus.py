"""Allaus pack — avalanche danger bulletin (honest link-out to the official source).

Andorra's avalanche danger bulletin ("Butlletí de perill d'allaus") is published by
the Servei Meteorològic at ``meteo.ad/estatneu`` during the winter season, on the
European 1–5 danger scale, by zone (north / centre / south). There is **no open
official machine-readable feed** — meteo.ad's API is access-gated and the only
structured copy is a third-party scraper's mirror, too fragile to depend on — so,
rather than invent or rely on an unofficial source, this pack provides the
authoritative link, the danger-scale reference and the seasonal caveat. The
high-risk terrain zones (A3) are available as a live map layer (GIS), separately.
"""
from __future__ import annotations

#: Official bulletin (Servei Meteorològic d'Andorra).
OFICIAL_URL = "https://www.meteo.ad/estatneu"

#: European avalanche danger scale (EAWS, 1–5), Catalan label + meaning.
ESCALA: tuple[tuple[int, str, str], ...] = (
    (1, "Feble", "Neu majoritàriament estable; allaus poc probables excepte sobrecàrrega forta en pendents extrems."),
    (2, "Moderat", "Neu moderadament estable en alguns pendents drets; allaus sobretot per sobrecàrrega forta."),
    (3, "Marcat", "Neu poc estable en molts pendents drets; allaus possibles amb sobrecàrrega feble. Precaució."),
    (4, "Fort", "Neu poc estable a la majoria de pendents; allaus probables amb sobrecàrrega feble, algunes de grans."),
    (5, "Molt fort", "Inestabilitat generalitzada; allaus espontànies grans i molt grans, fins i tot en terreny moderat."),
)

#: The three zones the Andorran bulletin reports.
ZONES: tuple[str, ...] = ("Nord", "Centre", "Sud")


def butlleti() -> dict:
    """The official avalanche bulletin reference: source link, 1–5 scale, zones.

    Static and honest — it never fabricates a current danger level; for the live
    level per zone the user opens the official bulletin (seasonal).
    """
    return {
        "titol": "Butlletí de perill d'allaus del Principat d'Andorra",
        "font": OFICIAL_URL,
        "escala": [
            {"nivell": nivell, "nom": nom, "significat": significat}
            for nivell, nom, significat in ESCALA
        ],
        "zones": list(ZONES),
        "nota": (
            "El nivell oficial (1-5 per zona) es publica a meteo.ad durant la "
            "temporada hivernal (aprox. desembre-abril). No hi ha API oberta "
            "oficial, així que no dono un nivell en viu: consulta el butlletí al "
            "web. Al mapa hi ha la capa Allaus A3 (terreny d'alt risc)."
        ),
    }
