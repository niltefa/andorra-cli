#!/usr/bin/env python3
"""Live health harness for Andorra CLI.

The unit tests run against a fake HTTP client: they prove the parsing is correct,
offline, at 100% coverage — but by design they never touch the real world. This
harness is the complement. It calls the tools that depend on an EXTERNAL source and
reports which sources are actually up right now, so a breakage — an IP block, a
moved endpoint, a dead host, a changed JSON shape — is caught here instead of by a
user. It is NOT part of the test suite and makes real network requests.

Only tools that really require it are probed: the ones backed by a live source.
Purely static/curated tools (emergency numbers, holiday lists, the duana guide,
official link-outs…) need no live check and are intentionally left out.

Usage:
    python health_check.py                 # every probe, grouped by source
    python health_check.py mobilitat osm   # only the named source groups
    python health_check.py --json          # machine-readable report
    python health_check.py --list          # list the source groups

Exit code is non-zero if any probe FAILED (raised) — EMPTY (reachable but no rows
right now, e.g. no road incidents) is not a failure.
"""
from __future__ import annotations

import sys
import time

from andorra_cli import tools

# Each probe: (call, note) grouped by the external SOURCE it exercises. The note is
# only used when the harness can't summarise the result itself.
PROBES: dict[str, list[tuple[str, object]]] = {
    "mobilitat (app.mobilitat.ad)": [
        ("traffic_incidents", lambda: tools.traffic_incidents()),
        ("travel_times", lambda: tools.travel_times()),
        ("snow_status", lambda: tools.snow_status()),
        ("cameras_list", lambda: tools.cameras_list()),
        ("punts_carrega", lambda: tools.punts_carrega()),
        ("cicland", lambda: tools.cicland()),
        ("aparcaments_oficials", lambda: tools.aparcaments_oficials()),
        ("salut_centres_oficials", lambda: tools.salut_centres_oficials()),
    ],
    "parking GIS (sit.andorralavella.ad)": [
        ("ocupacio_aparcaments", lambda: tools.ocupacio_aparcaments()),
    ],
    "Govern GIS (sig.govern.ad)": [
        ("preus_carburants", lambda: tools.preus_carburants()),
        ("turisme", lambda: tools.turisme()),
        ("patrimoni_cultural", lambda: tools.patrimoni_cultural()),
        ("arbres_singulars", lambda: tools.arbres_singulars()),
        ("estanys_andorra", lambda: tools.estanys_andorra()),
        ("poblacio_andorra", lambda: tools.poblacio_andorra()),
        ("estadistica_search", lambda: tools.estadistica_search("poblacio")),
    ],
    "geocoding & terreny (IDE)": [
        ("geocodifica_adreca", lambda: tools.geocodifica_adreca("avinguda meritxell 23")),
        ("geocodifica_inversa", lambda: tools.geocodifica_inversa(42.5080, 1.5248)),
        ("parcella_edificabilitat", lambda: tools.parcella_edificabilitat(42.4637, 1.4914)),
        ("riscos_geologics", lambda: tools.riscos_geologics(42.572, 1.488)),
        ("espais_protegits (llista)", lambda: tools.espais_protegits()),
        ("espais_protegits (punt)", lambda: tools.espais_protegits(42.591, 1.459)),
    ],
    "meteo.ad": [
        ("meteo_estacions", lambda: tools.meteo_estacions()),
    ],
    "Open-Meteo": [
        ("weather_forecast", lambda: tools.weather_forecast()),
        ("meteo_muntanya", lambda: tools.meteo_muntanya("Pas de la Casa")),
        ("qualitat_aire", lambda: tools.qualitat_aire()),
        ("pollen", lambda: tools.pollen()),
    ],
    "OpenStreetMap (Overpass)": [
        ("places_search", lambda: tools.places_search("restaurant", limit=10)),
        ("aparcaments", lambda: tools.aparcaments()),
        ("salut_centres", lambda: tools.salut_centres()),
        ("gimnasos", lambda: tools.gimnasos()),
    ],
    "World Bank": [
        ("stats_overview", lambda: tools.stats_overview()),
    ],
    "CASS (cass.ad)": [
        ("cass_novetats", lambda: tools.cass_novetats()),
    ],
    "BOPA (bopa.ad)": [
        ("bopa_latest", lambda: tools.bopa_latest()),
    ],
    "news / RTVA": [
        ("news_latest", lambda: tools.news_latest()),
        ("rtva_noticies", lambda: tools.rtva_noticies()),
    ],
    "agenda (agenda.ad / eventlab)": [
        ("events_upcoming", lambda: tools.events_upcoming()),
    ],
    "housing (buscocasa.ad)": [
        ("habitatge_cercar", lambda: tools.habitatge_cercar("lloguer")),
    ],
    "FEDA": [
        ("feda_talls", lambda: tools.feda_talls()),
    ],
    "buses (HAFAS / GTFS)": [
        ("bus_live", lambda: tools.bus_live()),
        ("transport_routes", lambda: tools.transport_routes()),
    ],
    "ski webcams (feratel)": [
        ("esqui_webcams", lambda: tools.esqui_webcams()),
    ],
    "auctions (saig/subhastes)": [
        ("subhastes_actives", lambda: tools.subhastes_actives()),
    ],
    "outdoors (wikiloc)": [
        ("wikiloc_rutes", lambda: tools.wikiloc_rutes()),
    ],
}


def _count(result) -> int | None:
    """A representative row count for a tool result, or None if not countable."""
    if isinstance(result, list):
        return len(result)
    if isinstance(result, dict):
        for key in ("count", "total", "total_endolls", "total_punts", "total_places"):
            if isinstance(result.get(key), int):
                return result[key]
        for key in ("pois", "centres", "aparcaments", "punts", "estacions", "features",
                    "items", "resultats", "bens", "arbres", "estanys", "riscos",
                    "parcelles", "espais", "documents", "subhastes"):
            if isinstance(result.get(key), list):
                return len(result[key])
    return None


def _run_one(call) -> tuple[str, str, float]:
    """Return (status, detail, millis) for a single probe call."""
    start = time.perf_counter()
    try:
        result = call()
    except Exception as exc:  # noqa: BLE001 - the harness reports every failure
        millis = (time.perf_counter() - start) * 1000
        return "FAIL", f"{type(exc).__name__}: {exc}"[:80], millis
    millis = (time.perf_counter() - start) * 1000
    if isinstance(result, dict) and result.get("disponible") is False:
        return "DOWN", "source unavailable (handled gracefully)", millis
    count = _count(result)
    if count is None:
        return "OK", "ok", millis
    if count == 0:
        return "EMPTY", "0 rows (reachable, none now)", millis
    return "OK", f"{count} rows", millis


def main(argv: list[str]) -> int:
    if "--list" in argv:
        for source in PROBES:
            print(source)
        return 0
    as_json = "--json" in argv
    wanted = [a.lower() for a in argv if not a.startswith("-")]

    groups = {
        source: probes
        for source, probes in PROBES.items()
        if not wanted or any(w in source.lower() for w in wanted)
    }

    report: list[dict] = []
    failures = 0
    for source, probes in groups.items():
        if not as_json:
            print(f"\n\033[1m{source}\033[0m")
        for name, call in probes:
            status, detail, millis = _run_one(call)
            if status in ("FAIL", "DOWN"):
                failures += 1
            report.append(
                {"source": source, "tool": name, "status": status,
                 "detail": detail, "ms": round(millis)}
            )
            if not as_json:
                mark = {"OK": "\033[32m✓\033[0m", "EMPTY": "\033[33m∅\033[0m",
                        "DOWN": "\033[31m⚑\033[0m", "FAIL": "\033[31m✗\033[0m"}[status]
                print(f"  {mark} {name:<24} {millis:6.0f}ms  {detail}")

    total = len(report)
    ok = sum(1 for r in report if r["status"] == "OK")
    empty = sum(1 for r in report if r["status"] == "EMPTY")
    down = sum(1 for r in report if r["status"] == "DOWN")
    fail = sum(1 for r in report if r["status"] == "FAIL")
    if as_json:
        import json
        print(json.dumps({"summary": {"total": total, "ok": ok, "empty": empty,
                                      "down": down, "fail": fail}, "probes": report},
                         ensure_ascii=False, indent=2))
    else:
        print(f"\n\033[1mResum:\033[0m {ok} OK · {empty} buits · {down} caigudes · "
              f"{fail} fallits (de {total} fonts en viu provades)")
        if down or fail:
            print("Fonts amb problema:")
            for r in report:
                if r["status"] in ("FAIL", "DOWN"):
                    print(f"  - {r['tool']} ({r['source']}): {r['detail']}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
