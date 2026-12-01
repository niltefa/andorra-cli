"""Statistics pack — Andorra's headline macro indicators (World Bank Open Data).

The Departament d'Estadística's own open data (estadistica.ad, an ArcGIS
Enterprise portal) is wired up in the :mod:`estadistica` pack — the Govern's
granular, dataset-level figures. This pack is the companion macro source: the
World Bank Open Data API serves Andorra's headline indicators as clean JSON with
no key — reliable time-series (population, GDP, inflation…) useful on their own
and for cross-checking the portal.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..core import http

API_URL = "https://api.worldbank.org/v2/country/AND/indicator/"

#: key → (World Bank series code, Catalan label, unit)
INDICATORS: dict[str, tuple[str, str, str]] = {
    "poblacio": ("SP.POP.TOTL", "Població", "habitants"),
    "pib": ("NY.GDP.MKTP.CD", "PIB", "US$"),
    "pib_per_capita": ("NY.GDP.PCAP.CD", "PIB per càpita", "US$"),
    "creixement_pib": ("NY.GDP.MKTP.KD.ZG", "Creixement del PIB", "%"),
    "inflacio": ("FP.CPI.TOTL.ZG", "Inflació (IPC)", "%"),
    "esperanca_vida": ("SP.DYN.LE00.IN", "Esperança de vida", "anys"),
    "turistes": ("ST.INT.ARVL", "Arribades de turistes", "persones"),
}


@dataclass(frozen=True, slots=True)
class Indicator:
    key: str
    label: str
    value: float | None
    year: str | None
    unit: str

    def to_dict(self) -> dict:
        return {"key": self.key, "label": self.label, "value": self.value, "year": self.year, "unit": self.unit}


def _rows(payload) -> list:
    if isinstance(payload, list) and len(payload) > 1 and isinstance(payload[1], list):
        return payload[1]
    return []


def parse_indicator(payload, *, key: str, label: str, unit: str) -> Indicator | None:
    """Parse a World Bank indicator response (``[meta, rows]``) into one value."""
    rows = _rows(payload)
    if not rows:
        return None
    row = rows[0]
    return Indicator(key=key, label=label, value=row.get("value"), year=row.get("date"), unit=unit)


def indicator(key: str, *, client: http.HttpClient | None = None) -> Indicator | None:
    """Fetch the latest value of one indicator for Andorra."""
    if key not in INDICATORS:
        raise KeyError(f"unknown indicator: {key!r}")
    client = client or http.default_client
    code, label, unit = INDICATORS[key]
    payload = client.get_json(f"{API_URL}{code}?format=json&mrnev=1")
    return parse_indicator(payload, key=key, label=label, unit=unit)


def overview(*, client: http.HttpClient | None = None) -> list[Indicator]:
    """Fetch every headline indicator for Andorra (latest available value)."""
    client = client or http.default_client
    out: list[Indicator] = []
    for key in INDICATORS:
        value = indicator(key, client=client)
        if value is not None:
            out.append(value)
    return out
