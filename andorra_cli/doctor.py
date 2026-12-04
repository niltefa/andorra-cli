"""Config doctor — tells each user exactly what to set up for 100% of the tools.

Most tools need no setup: they read official sources *live* over the network.
A few need a one-time step that only the user can do — install the MCP SDK,
register an IP, or point an env var at a local data/render directory. :func:`report`
inspects the environment and the filesystem (both injectable, so it is fully
testable offline) and returns a status per concern, with the exact fix.
"""
from __future__ import annotations

import importlib.util
import os
from collections.abc import Callable

#: Status meanings: ``ok`` done · ``action`` needs the user · ``optional`` nice-to-have.
Status = str


def _default_data_dir(env: dict) -> str:
    override = env.get("ANDORRA_CLI_DATA")
    if override:
        return override
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(os.path.dirname(here), "data")


def report(
    *,
    env: dict | None = None,
    exists: Callable[[str], bool] | None = None,
    has_module: Callable[[str], bool] | None = None,
) -> dict:
    """Return the configuration checklist for this installation.

    Each item has ``id``, ``title``, ``status``, ``detail`` and ``fix``. ``ready``
    is True when nothing is left in the ``action`` state.
    """
    env = os.environ if env is None else env
    exists = os.path.exists if exists is None else exists
    has_module = (
        (lambda name: importlib.util.find_spec(name) is not None)
        if has_module is None
        else has_module
    )

    data_dir = _default_data_dir(env)
    agenda_cache = env.get("ANDORRA_AGENDA_CACHE")
    items: list[dict] = []

    items.append(
        {
            "id": "mcp_sdk",
            "title": "MCP server SDK (to expose the tools to an agent)",
            "status": "ok" if has_module("mcp") else "action",
            "detail": "Needed only for `python -m andorra_cli.server`; the CLI works without it.",
            "fix": 'pip install -e ".[mcp]"',
        }
    )
    items.append(
        {
            "id": "data_dir",
            "title": "Local data directory (alerts + pharmacy JSON)",
            "status": "ok" if exists(data_dir) else "action",
            "detail": f"Used by watch/alert state and the pharmacy roster cache: {data_dir}",
            "fix": f'mkdir -p "{data_dir}"  (or set ANDORRA_CLI_DATA to an existing path)',
        }
    )
    items.append(
        {
            "id": "agenda_cache",
            "title": "Events agenda multi-source cache (optional enrichment)",
            "status": "ok" if agenda_cache and exists(agenda_cache) else "optional",
            "detail": "Without it, events_upcoming still works from the official RSS; "
            "with it, it merges the rendered multi-source aggregator.",
            "fix": "Set ANDORRA_AGENDA_CACHE to a JSON file your headless renderer writes.",
        }
    )
    items.append(
        {
            "id": "farma_data",
            "title": "Pharmacy on-duty cache (monthly official PDF → JSON)",
            "status": "ok" if exists(os.path.join(data_dir, "farma")) else "optional",
            "detail": "farmacia_guardia reads the official PDF on first use each month and "
            "caches it here; if govern.ad is unreachable it still returns the PDF link.",
            "fix": "Nothing to do: it is created on the first farmacia_guardia call "
            "(the data dir must be writable to cache).",
        }
    )
    items.append(
        {
            "id": "meteo_ip",
            "title": "Official meteo.ad API (IP allow-list) — optional upgrade",
            "status": "optional",
            "detail": "Weather already works with no setup via the Open-Meteo source; "
            "meteo.ad only adds the national service, and it grants access by fixed IP.",
            "fix": "Request Open-Data access for your server's IP at meteo.ad.",
        }
    )
    items.append(
        {
            "id": "live_urls",
            "title": "Hosted docs/map URLs (optional)",
            "status": "ok"
            if env.get("ANDORRA_CLI_DOCS_URL") and env.get("ANDORRA_CLI_MAP_URL")
            else "optional",
            "detail": "Only if you host the living-docs/map web app; tools return relative "
            "paths otherwise.",
            "fix": "Set ANDORRA_CLI_DOCS_URL and ANDORRA_CLI_MAP_URL to your deployment.",
        }
    )

    actions = [i for i in items if i["status"] == "action"]
    return {
        "checks": items,
        "ready": not actions,
        "pending_actions": len(actions),
    }
