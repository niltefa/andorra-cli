"""Public-holidays pack — Andorra's national holidays (festes de caràcter nacional).

Pure and offline: the fixed-date holidays plus the movable Easter-based ones,
computed for any year with the Gregorian Easter algorithm. This is the habitual
national set; the authoritative per-year list is published in the BOPA, and each
parish adds its own festa major and Carnaval on top.
"""
from __future__ import annotations

from datetime import date, timedelta

#: (month, day, name) — fixed-date national holidays.
FIXED: tuple[tuple[int, int, str], ...] = (
    (1, 1, "Cap d'Any"),
    (1, 6, "Reis"),
    (3, 14, "Dia de la Constitució"),
    (5, 1, "Festa del Treball"),
    (8, 15, "L'Assumpció"),
    (9, 8, "Nostra Senyora de Meritxell (Diada Nacional)"),
    (11, 1, "Tots Sants"),
    (12, 8, "La Immaculada"),
    (12, 25, "Nadal"),
    (12, 26, "Sant Esteve"),
)


def easter(year: int) -> date:
    """Gregorian Easter Sunday (anonymous/Butcher algorithm)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    ll = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ll) // 451
    month = (h + ll - 7 * m + 114) // 31
    day = ((h + ll - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def festius(year: int) -> list[dict]:
    """Every national holiday for *year*, sorted by date (fixed + movable)."""
    es = easter(year)
    items = [(date(year, mo, da), nom, "fix") for mo, da, nom in FIXED]
    items += [
        (es - timedelta(days=2), "Divendres Sant", "mòbil"),
        (es + timedelta(days=1), "Dilluns de Pasqua", "mòbil"),
        (es + timedelta(days=50), "Dilluns de Pentecosta", "mòbil"),
    ]
    items.sort(key=lambda t: t[0])
    return [{"data": d.isoformat(), "nom": nom, "tipus": t} for d, nom, t in items]


def propers(today: date, n: int = 3) -> list[dict]:
    """The next *n* holidays on or after *today* (crossing into next year if needed)."""
    iso = today.isoformat()
    upcoming = [h for h in festius(today.year) if h["data"] >= iso]
    if len(upcoming) < n:
        upcoming += festius(today.year + 1)
    return upcoming[:n]
