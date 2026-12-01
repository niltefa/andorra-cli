"""Classifieds pack — second-hand goods and job offers from Andorra's classifieds.

Two sibling portals share one server-rendered CMS (the same family as BuscoCasa in
:mod:`andorra_cli.packs.housing`): **busco.ad** (second-hand goods) and
**buscofeina.ad** (job offers). This pack reads their public "latest ads" pages on
demand — and only if ``robots.txt`` allows it (see
:func:`andorra_cli.packs.housing.robots_allows`) — normalizing each card into an
:class:`Anunci`.

These are **private** Andorran portals, not official government sources: Andorra
publishes no open feed of private job offers or second-hand goods. Callers say so
explicitly, and the official employment hub (Servei d'Ocupació) is surfaced
alongside the live offers by :func:`andorra_cli.tools.feina_ofertes`.
"""
from __future__ import annotations

import html as _html
import re
from dataclasses import dataclass, field

from ..core import http
from ..core.models import Source
from .housing import _parish, robots_allows

#: busco.ad — second-hand goods (electronics, home, bikes, vehicles…), live.
BUSCO = Source(
    key="busco",
    name="Busco.ad",
    url="https://www.busco.ad/ca/darrersanuncis",
    lang="ca",
)

#: buscofeina.ad — job offers across Andorra, live.
BUSCOFEINA = Source(
    key="buscofeina",
    name="BuscoFeina.ad",
    url="https://www.buscofeina.ad/ca/darrersanuncis",
    lang="ca",
)

_TAG_RE = re.compile(r"<[^>]+>")
_H2_RE = re.compile(r"<h2[^>]*>(.*?)</h2>", re.S)
_PRICE_RE = re.compile(r"(\d[\d.]*)\s*(?:&euro;|€)")


@dataclass(frozen=True, slots=True)
class Anunci:
    title: str
    url: str
    parish: str | None = None
    price_eur: float | None = None
    raw: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "url": self.url,
            "parish": self.parish,
            "price_eur": self.price_eur,
        }


def _text(fragment: str) -> str:
    return " ".join(_html.unescape(_TAG_RE.sub(" ", fragment or "")).split())


def _parish_from_slug(slug: str) -> str | None:
    """The parish is the tail of the ad slug (e.g. ``...-andorra-la-vella``)."""
    return _parish(slug.replace("-", " "))


def parse_busco(payload: bytes, *, segment: str) -> list[Anunci]:
    """Parse a busco-family 'latest ads' page into :class:`Anunci` objects (pure).

    *segment* is the URL path kind (``"article"`` for goods, ``"treball"`` for
    jobs). Cards without a title are skipped; price/parish are best-effort and left
    ``None`` when the card does not state them (never invented).
    """
    text = payload.decode("utf-8", errors="replace")
    anchor_re = re.compile(
        r'<a href="([^"]*/ca/' + segment + r'/\d+/[^"]*)"(.*?)</a>', re.S
    )
    slug_re = re.compile(r"/ca/" + segment + r"/\d+/([^/?#\"]+)")
    out: list[Anunci] = []
    for match in anchor_re.finditer(text):
        url, body = match.group(1), match.group(2)
        h2 = _H2_RE.search(body)
        title = _text(h2.group(1)) if h2 else ""
        if not title:
            continue
        slug_m = slug_re.search(url)
        slug = slug_m.group(1) if slug_m else ""
        price = _PRICE_RE.search(body)
        out.append(
            Anunci(
                title=title,
                url=url,
                parish=_parish_from_slug(slug),
                price_eur=float(price.group(1).replace(".", "")) if price else None,
            )
        )
    return out


def filter_anuncis(
    anuncis: list[Anunci],
    *,
    max_price: float | None = None,
    parish: str | None = None,
    query: str | None = None,
) -> list[Anunci]:
    """Filter ads by price ceiling, parish and free text (sorted by price asc)."""
    results = list(anuncis)
    if max_price is not None:
        results = [x for x in results if x.price_eur is not None and x.price_eur <= max_price]
    if parish:
        where = parish.lower()
        results = [x for x in results if x.parish and where in x.parish.lower()]
    if query:
        needle = query.lower()
        results = [x for x in results if needle in x.title.lower()]
    results.sort(key=lambda x: (x.price_eur if x.price_eur is not None else float("inf")))
    return results


def _fetch(source: Source, segment: str, client: http.HttpClient | None) -> list[Anunci]:
    """Robots-gated fetch of one portal; returns [] if disallowed or unreachable."""
    client = client or http.default_client
    if not robots_allows(source.url, client=client):
        return []
    try:
        return parse_busco(client.get(source.url), segment=segment)
    except Exception:
        return []


def segona_ma(*, client: http.HttpClient | None = None) -> list[Anunci]:
    """Live second-hand goods from busco.ad (robots-gated)."""
    return _fetch(BUSCO, "article", client)


def feina(*, client: http.HttpClient | None = None) -> list[Anunci]:
    """Live job offers from buscofeina.ad (robots-gated)."""
    return _fetch(BUSCOFEINA, "treball", client)
