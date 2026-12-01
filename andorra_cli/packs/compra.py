"""Compra pack — gyms, shops and supermarkets for Andorra, from OpenStreetMap.

Gyms ("gimnasos"), shops ("botigues") and supermarkets ("supermercats") are all
*named businesses* already classified by the :mod:`grogues` directory (open
OpenStreetMap data under the ODbL). This pack is a thin, focused layer over it so
each intent is a first-class, filterable tool — nothing is scraped or invented.

On prices: Andorra has **no official, open, per-product price feed** for its
supermarkets, so this pack never states or compares shelf prices (that would be
humo). It points instead to the authoritative real sources — the one supermarket
with a full online shop and real prices (Carrefour · Andorra 2000), and the
official price *evolution* (IPC / inflació) served by the statistics packs.
"""
from __future__ import annotations

from ..core import http
from . import grogues

#: Subcategory labels (as classified by :mod:`grogues`) that count as a gym or
#: sports centre.
GIMNAS_CATEGORIES: frozenset[str] = frozenset({"Gimnàs", "Centre esportiu"})
#: Subcategory label for a supermarket.
SUPERMERCAT_CATEGORIA = "Supermercat"
#: Group label for retail shops ("comerç").
COMERC_GRUP = "Comerç"

#: Honest price guidance. There is no open, official per-product price source for
#: Andorran supermarkets, so we never state or compare shelf prices — we point to
#: the real sources instead.
PREUS_INFO: dict = {
    "nota": (
        "No hi ha cap font oficial i oberta de preus per producte dels "
        "supermercats d'Andorra, així que no indico ni comparo preus concrets "
        "(mai me'ls invento)."
    ),
    "preus_reals_en_linia": {
        "nom": "Carrefour · Andorra 2000",
        "web": "https://alimentacio.andorra2000.ad",
        "descripcio": (
            "Botiga en línia oficial amb preus reals de prestatge; és l'únic "
            "supermercat d'Andorra amb catàleg complet en línia."
        ),
    },
    "evolucio_de_preus": (
        "Per a l'evolució oficial dels preus (IPC / inflació) fes servir les "
        "dades d'estadística (indicador 'inflacio')."
    ),
    "comparador": (
        "No existeix cap comparador oficial multi-supermercat; per a un preu "
        "concret, consulta la botiga en línia de Carrefour o visita les botigues."
    ),
}


def _directori(parish: str | None, client: http.HttpClient | None) -> list[dict]:
    """All named Andorran businesses (OSM), from the tested grogues directory."""
    # Ask for a generous page; grogues caps internally, and we filter afterwards.
    return grogues.directori(parish=parish, limit=400, client=client)


def gimnasos(
    parish: str | None = None, *, limit: int = 40, client: http.HttpClient | None = None
) -> list[dict]:
    """Gyms and sports centres in Andorra (OpenStreetMap), optionally by parish."""
    rows = [r for r in _directori(parish, client) if r["categoria"] in GIMNAS_CATEGORIES]
    return rows[: max(0, limit)]


def supermercats(
    parish: str | None = None, *, limit: int = 40, client: http.HttpClient | None = None
) -> list[dict]:
    """Supermarkets in Andorra (name, chain, address, location) from OpenStreetMap."""
    rows = [r for r in _directori(parish, client) if r["categoria"] == SUPERMERCAT_CATEGORIA]
    return rows[: max(0, limit)]


def botigues(
    tipus: str | None = None,
    parish: str | None = None,
    *,
    limit: int = 40,
    client: http.HttpClient | None = None,
) -> list[dict]:
    """Retail shops in Andorra (OpenStreetMap), optionally by type and parish.

    ``tipus`` is a case-insensitive fragment of the shop category (e.g. ``"roba"``,
    ``"fleca"``, ``"sabat"``, ``"electr"``).
    """
    rows = [r for r in _directori(parish, client) if r["grup"] == COMERC_GRUP]
    if tipus:
        needle = tipus.lower()
        rows = [r for r in rows if needle in r["categoria"].lower()]
    return rows[: max(0, limit)]
