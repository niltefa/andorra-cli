"""Fiscal pack — Andorra's recurring tax calendar for residents and the self-employed.

The main obligations follow a fixed yearly pattern set by law. We encode that
recurring calendar (which tax, how often, the declaration window) and compute the
upcoming deadlines, and we ALWAYS link to the official Departament de Tributs i de
Fronteres for the authoritative, exact dates — the windows here are the standard
legal ones, orientative, never a substitute for the official calendar.
"""
from __future__ import annotations

from datetime import date

OFICIAL = "https://www.impostos.ad/"

#: Recurring obligations as ``(impost, descripció, periodicitat, [(mes_ini, mes_fi)])``.
#: Month windows are the standard legal declaration periods (confirm at impostos.ad).
OBLIGACIONS: tuple[tuple[str, str, str, tuple[tuple[int, int], ...]], ...] = (
    (
        "IRPF",
        "Declaració de l'impost sobre la renda de l'exercici anterior.",
        "Anual",
        ((4, 9),),  # 1 d'abril – 30 de setembre
    ),
    (
        "IGI",
        "Liquidació de l'impost general indirecte (règim trimestral).",
        "Trimestral",
        ((1, 1), (4, 4), (7, 7), (10, 10)),  # mes següent a cada trimestre
    ),
    (
        "Impost de societats",
        "Declaració de l'impost sobre societats (societats i negocis).",
        "Anual",
        ((7, 7),),  # dins el termini posterior al tancament (orientatiu)
    ),
)


def _window(year: int, mes_ini: int, mes_fi: int) -> tuple[date, date]:
    """First day of *mes_ini* to last day of *mes_fi* in *year*."""
    start = date(year, mes_ini, 1)
    end = date(year, mes_fi, 28)
    for day in (31, 30, 29):
        try:
            end = date(year, mes_fi, day)
            break
        except ValueError:
            continue
    return start, end


def calendari(year: int | None = None, *, today: date | None = None) -> list[dict]:
    """The recurring tax obligations for *year* with their declaration windows."""
    today = today or date.today()
    year = year or today.year
    out: list[dict] = []
    for impost, descripcio, periodicitat, windows in OBLIGACIONS:
        periodes = []
        for mes_ini, mes_fi in windows:
            start, end = _window(year, mes_ini, mes_fi)
            periodes.append({"inici": start.isoformat(), "fi": end.isoformat()})
        out.append(
            {
                "impost": impost,
                "descripcio": descripcio,
                "periodicitat": periodicitat,
                "periodes": periodes,
                "oficial": OFICIAL,
            }
        )
    return out


def propers(today: date | None = None) -> list[dict]:
    """Upcoming declaration windows (open now or ahead) this year, soonest first."""
    today = today or date.today()
    items: list[dict] = []
    for entry in calendari(today.year, today=today):
        for periode in entry["periodes"]:
            fi = date.fromisoformat(periode["fi"])
            if fi >= today:
                inici = date.fromisoformat(periode["inici"])
                items.append(
                    {
                        "impost": entry["impost"],
                        "inici": periode["inici"],
                        "fi": periode["fi"],
                        "obert": inici <= today <= fi,
                        "oficial": OFICIAL,
                    }
                )
    items.sort(key=lambda r: r["fi"])
    return items
