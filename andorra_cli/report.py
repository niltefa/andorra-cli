"""Report builder — assembles the "Radiografia d'Andorra" living document.

Pure presentation helpers (data in → Markdown out, with Mermaid charts the live
document renders) plus :func:`build`, which lays the sections into an injected
:class:`~andorra_cli.docs.DocStore`. No network here: the caller fetches the data
and passes it in, so the whole module is testable offline.
"""
from __future__ import annotations

from .docs import url_for


def _fmt(n) -> str:
    """Group thousands with a dot: 24836 → '24.836'. Non-numbers pass through."""
    if not isinstance(n, (int, float)):
        return "—" if n is None else str(n)
    return f"{int(round(n)):,}".replace(",", ".")


def total_serie(poblacions: list[dict]) -> dict:
    """Sum the per-town yearly series into a national {year: total} series, sorted."""
    totals: dict[int, int] = {}
    for place in poblacions:
        for year, value in (place.get("serie") or {}).items():
            if isinstance(value, (int, float)):
                totals[year] = totals.get(year, 0) + value
    return dict(sorted(totals.items()))


def md_poblacio(parroquies: list[dict]) -> str:
    """Pie chart + table of current population by parish."""
    if not parroquies:
        return "_Sense dades de població._"
    rows, pie = [], []
    for item in parroquies:
        name = item.get("parroquia", "—")
        value = next((v for k, v in item.items() if k != "parroquia"), 0)
        rows.append(f"| {name} | {_fmt(value)} |")
        pie.append(f'    "{name}" : {int(value or 0)}')
    chart = "```mermaid\npie showData\n    title Població per parròquia\n" + "\n".join(pie) + "\n```"
    table = "| Parròquia | Habitants |\n|---|---:|\n" + "\n".join(rows)
    return f"{chart}\n\n{table}"


def md_evolucio(serie: dict) -> str:
    """Line chart of the national population over the years."""
    if not serie:
        return "_Sense sèrie temporal._"
    years = list(serie.keys())
    values = [int(serie[y]) for y in years]
    axis = "[" + ", ".join(str(y) for y in years) + "]"
    line = "[" + ", ".join(str(v) for v in values) + "]"
    total = _fmt(values[-1])
    chart = (
        "```mermaid\nxychart-beta\n    title \"Evolució de la població d'Andorra\"\n"
        f"    x-axis {axis}\n    y-axis \"Habitants\"\n    line {line}\n```"
    )
    return f"{chart}\n\nPoblació actual: **{total}** habitants."


def md_macro(indicators: list[dict]) -> str:
    """Table of World Bank macro indicators."""
    if not indicators:
        return "_Sense indicadors macro._"
    rows = [
        f"| {i.get('label', '—')} | {_fmt(i.get('value'))} {i.get('unit', '')} | {i.get('year', '—')} |"
        for i in indicators
    ]
    return "| Indicador | Valor | Any |\n|---|---:|---|\n" + "\n".join(rows)


def md_muntanya(refugis: list[dict]) -> str:
    """Summary of the refuge network plus the highest refuges."""
    if not refugis:
        return "_Sense dades de refugis._"
    with_alt = [r for r in refugis if isinstance(r.get("altitud"), (int, float))]
    top = sorted(with_alt, key=lambda r: r["altitud"], reverse=True)[:5]
    lines = [f"- **{r['nom']}** — {_fmt(r['altitud'])} m ({r.get('tipus', '')})" for r in top]
    head = f"**{len(refugis)} refugis** de muntanya."
    return head + ("\n\nEls més alts:\n" + "\n".join(lines) if lines else "")


def md_festius(propers: list[dict]) -> str:
    """Bullet list of the upcoming public holidays."""
    if not propers:
        return "_Sense festius propers._"
    return "\n".join(f"- **{f.get('data', '')}** · {f.get('nom', '')}" for f in propers)


def find_place(poblacions: list[dict], needle: str) -> dict | None:
    """First populated place whose name contains *needle* (case-insensitive)."""
    key = (needle or "").strip().lower()
    if not key:
        return None
    for place in poblacions:
        if key in (place.get("poblacio") or "").lower():
            return place
    return None


def md_poble(place: dict) -> str:
    """Line chart + trend for one town's population series."""
    nom = place.get("poblacio", "—")
    parr = place.get("parroquia", "")
    serie = place.get("serie") or {}
    if not serie:
        return f"**{nom}** · {parr}\n\n_Sense sèrie temporal._"
    years = list(serie.keys())
    values = [int(serie[y]) for y in years]
    axis = "[" + ", ".join(str(y) for y in years) + "]"
    line = "[" + ", ".join(str(v) for v in values) + "]"
    first, last = values[0], values[-1]
    delta = last - first
    pct = (delta / first * 100) if first else 0.0
    chart = (
        f'```mermaid\nxychart-beta\n    title "Evolució de {nom}"\n'
        f'    x-axis {axis}\n    y-axis "Habitants"\n    line {line}\n```'
    )
    trend = f"De {years[0]} a {years[-1]}: **{_fmt(first)} → {_fmt(last)}** ({'+' if delta >= 0 else ''}{_fmt(delta)}, {pct:+.1f}%)."
    return f"**{nom}** · {parr}\n\n{chart}\n\n{trend}"


def ranking_creixement(poblacions: list[dict], *, n: int = 10, creix: bool = True) -> list[dict]:
    """Towns ranked by population growth % over their series (most-growing first)."""
    out = []
    for place in poblacions:
        serie = place.get("serie") or {}
        if len(serie) < 2:
            continue
        yrs = sorted(serie)
        first, last = serie[yrs[0]], serie[yrs[-1]]
        if not first:
            continue
        out.append(
            {
                "poblacio": place.get("poblacio", "—"),
                "parroquia": place.get("parroquia", ""),
                "inici": first,
                "actual": last,
                "pct": round((last - first) / first * 100, 1),
            }
        )
    out.sort(key=lambda r: r["pct"], reverse=creix)
    return out[: max(0, n)]


def _current(place: dict) -> int:
    if isinstance(place.get("actual"), (int, float)):
        return int(place["actual"])
    serie = place.get("serie") or {}
    return int(serie[max(serie)]) if serie else 0


def md_comparar(places: list[dict]) -> str:
    """Bar chart + table comparing several towns' population."""
    if not places:
        return "_Sense pobles per comparar._"
    names = [p.get("poblacio", "—") for p in places]
    currents = [_current(p) for p in places]
    axis = "[" + ", ".join(f'"{n}"' for n in names) + "]"
    bar = "[" + ", ".join(str(c) for c in currents) + "]"
    chart = (
        '```mermaid\nxychart-beta\n    title "Població actual"\n'
        f'    x-axis {axis}\n    y-axis "Habitants"\n    bar {bar}\n```'
    )
    rows = []
    for place in places:
        serie = place.get("serie") or {}
        if serie:
            yrs = sorted(serie)
            first, last = serie[yrs[0]], serie[yrs[-1]]
            pct = ((last - first) / first * 100) if first else 0.0
            rows.append(f"| {place.get('poblacio', '—')} | {_fmt(first)} ({yrs[0]}) | {_fmt(last)} ({yrs[-1]}) | {pct:+.1f}% |")
        else:
            rows.append(f"| {place.get('poblacio', '—')} | — | — | — |")
    table = "| Poble | Inici | Actual | Δ% |\n|---|---:|---:|---:|\n" + "\n".join(rows)
    return f"{chart}\n\n{table}"


def build(data: dict, *, store) -> dict:
    """Create the document in *store* from *data* and return its id/url/title."""
    doc = store.create("Radiografia d'Andorra")
    serie = total_serie(data.get("poblacions") or [])
    store.add_section(doc.id, "Població per parròquia", md_poblacio(data.get("parroquies") or []))
    store.add_section(doc.id, "Evolució de la població", md_evolucio(serie))
    store.add_section(doc.id, "Macroeconomia", md_macro(data.get("indicators") or []))
    store.add_section(doc.id, "Muntanya i refugis", md_muntanya(data.get("refugis") or []))
    store.add_section(doc.id, "Pròxims festius", md_festius(data.get("festius") or []))
    return {"id": doc.id, "url": url_for(doc.id), "title": doc.title}
