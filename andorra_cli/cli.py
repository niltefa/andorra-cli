"""`andorra` — the standalone command-line interface.

Thin wrapper over :mod:`andorra_cli.tools`, so the terminal and the MCP server
share one implementation. Network commands accept an injected client for tests.
"""
from __future__ import annotations

import argparse
import json
import sys

from . import doctor, tools
from .core import http

_DOCTOR_MARK = {"ok": "[ok]  ", "action": "[TODO]", "optional": "[opt] "}


def _format(item: dict) -> str:
    head = item.get("title") or item.get("name") or "?"
    tail = item.get("url") or ""
    extra = []
    for key in ("source_name", "category", "parish", "start", "operation", "price_eur"):
        value = item.get(key)
        if value:
            extra.append(str(value))
    suffix = f"  [{' · '.join(extra)}]" if extra else ""
    return f"• {head}{suffix}\n  {tail}".rstrip()


def _emit(items, as_json: bool) -> None:
    if as_json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return
    if not items:
        print("Cap resultat.")
        return
    for item in items:
        print(_format(item))


def _print_doctor(rep: dict) -> None:
    print("Andorra CLI — configuració\n")
    for check in rep["checks"]:
        mark = _DOCTOR_MARK.get(check["status"], "[?]   ")
        print(f"{mark} {check['title']}")
        print(f"       {check['detail']}")
        if check["status"] != "ok":
            print(f"       → {check['fix']}")
    if rep["ready"]:
        print("\nTot a punt: cap acció obligatòria pendent.")
    else:
        print(f"\n{rep['pending_actions']} acció(ns) recomanada(es) — vegeu els [TODO].")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="andorra", description="Andorra CLI — agent-first assistant for the Principality")
    parser.add_argument("--json", action="store_true", help="output raw JSON")
    sub = parser.add_subparsers(dest="cmd")

    p_news = sub.add_parser("news", help="latest Andorran news")
    p_news.add_argument("--source")
    p_news.add_argument("--query")
    p_news.add_argument("--limit", type=int, default=10)

    p_events = sub.add_parser("events", help="cultural agenda")
    p_events.add_argument("--parish")
    p_events.add_argument("--query")
    p_events.add_argument("--limit", type=int, default=20)

    p_places = sub.add_parser("places", help="restaurants and points of interest")
    p_places.add_argument("--kind", default="restaurant")
    p_places.add_argument("--query")
    p_places.add_argument("--parish")
    p_places.add_argument("--limit", type=int, default=25)

    p_tramits = sub.add_parser("tramits", help="administrative procedures catalog")
    p_tramits.add_argument("--query")
    p_tramits.add_argument("--category")

    p_bopa = sub.add_parser("bopa", help="official gazette search links")
    p_bopa.add_argument("query")

    sub.add_parser("doctor", help="check what needs configuring to use every tool")

    return parser


def main(argv: list[str] | None = None, *, client: http.HttpClient | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.cmd == "news":
        items = tools.news_latest(args.source, args.limit, args.query, client=client)
    elif args.cmd == "events":
        items = tools.events_upcoming(args.parish, args.query, args.limit, client=client)
    elif args.cmd == "places":
        items = tools.places_search(args.kind, args.query, args.parish, args.limit, client=client)
    elif args.cmd == "tramits":
        items = tools.tramits_search(args.query, args.category)
    elif args.cmd == "bopa":
        result = tools.bopa_search(args.query, client=client)
        if not result.get("disponible", True):
            # The search index is down: say so instead of printing an empty list.
            if args.json:
                print(json.dumps(result, ensure_ascii=False, indent=2))
            else:
                link = result.get("cerca_oficial") or result["font_oficial"]
                print(f"{result['nota']}\n  {link}", file=sys.stderr)
            return 1
        items = result["documents"]
    elif args.cmd == "doctor":
        rep = doctor.report()
        if args.json:
            print(json.dumps(rep, ensure_ascii=False, indent=2))
        else:
            _print_doctor(rep)
        return 0
    else:
        parser.print_help()
        return 1

    _emit(items, args.json)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
