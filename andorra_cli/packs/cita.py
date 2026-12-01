"""Cita prèvia pack — live appointment availability at Govern offices.

The Govern's appointment system (``cita.govern.ad``) runs on **Qmatic Web
Booking**, whose public REST API serves *availability* with no authentication —
the same calls the official booking page makes when a citizen opens the
calendar. This pack only **reads** that availability (offices → services →
available dates → available times) so a resident can see when the next slot is;
it never books anything and sends no personal data. To actually reserve, the
resident follows the official link (:data:`BOOK_URL`) with their own identity.

Nothing here is invented: offices, services and slots all come straight from the
official endpoint, and when there is no availability the list is simply empty.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import datetime

from ..core import http

BASE = "https://cita.govern.ad/qmaticwebbooking"
REST = f"{BASE}/rest/schedule"
#: The official page where the resident actually books (with their identity).
BOOK_URL = f"{BASE}/#/"
FONT = "Govern d'Andorra · Cita prèvia (cita.govern.ad, Qmatic)"

#: Availability changes; keep a short cache only.
_client = http.HttpClient(timeout=20.0, cache_ttl=120)

#: The Qmatic backend occasionally returns a transient 400; retry a few times.
_ATTEMPTS = 3


def _get(url: str, client: http.HttpClient | None):
    """GET JSON with a few retries (the Qmatic endpoint 400s intermittently)."""
    client = client or _client
    error: http.HttpError | None = None
    for _ in range(_ATTEMPTS):
        try:
            return client.get_json(url, headers={"Accept": "application/json"})
        except http.HttpError as exc:
            error = exc
    raise error


def _norm(text: str) -> str:
    """Accent-insensitive, lowercase, alphanumeric-collapsed key for matching."""
    stripped = unicodedata.normalize("NFKD", text or "")
    stripped = stripped.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", " ", stripped).strip()


def _match(items: list[dict], query: str) -> dict | None:
    """First item whose ``nom`` matches ``query`` (exact, then substring)."""
    q = _norm(query)
    if not q:
        return None
    for item in items:
        if _norm(item["nom"]) == q:
            return item
    for item in items:
        key = _norm(item["nom"])
        if q in key or key in q:
            return item
    return None


def _branch(raw: dict) -> dict:
    """Public shape of a Qmatic branch (office)."""
    parts = [raw.get("addressLine1"), raw.get("addressLine2")]
    adreca = ", ".join(p for p in parts if p)
    return {
        "id": raw.get("id"),
        "nom": raw.get("name"),
        "adreca": adreca or None,
        "ciutat": raw.get("addressCity") or None,
        "cp": raw.get("addressZip") or None,
        "telefon": raw.get("phone") or None,
        "email": raw.get("email") or None,
    }


def branches(*, client: http.HttpClient | None = None) -> list[dict]:
    """The Govern's appointment offices (branches)."""
    return [_branch(b) for b in _get(f"{REST}/branches", client)]


def services(branch_id: str, *, client: http.HttpClient | None = None) -> list[dict]:
    """The services bookable at an office."""
    raw = _get(f"{REST}/branches/{branch_id}/services", client)
    return [{"id": s.get("id"), "nom": s.get("name")} for s in raw]


def resolve(
    office: str, service: str, *, client: http.HttpClient | None = None
) -> dict | None:
    """Resolve office + service names to their Qmatic ids (accent/substring match).

    Returns ``{branch_id, branch_name, service_id, service_name}`` or ``None`` when
    either the office or the service can't be found. Used to pin down a cita alert.
    """
    branch = _match(branches(client=client), office)
    if branch is None:
        return None
    svc = _match(services(branch["id"], client=client), service)
    if svc is None:
        return None
    return {
        "branch_id": branch["id"],
        "branch_name": branch["nom"],
        "service_id": svc["id"],
        "service_name": svc["nom"],
    }


def _value(item, *keys):
    """A plain string from a Qmatic entry that may be a string or a dict."""
    if isinstance(item, str):
        return item
    for key in keys:
        if item.get(key):
            return item[key]
    return None


def dates(
    branch_id: str, service_id: str, *, client: http.HttpClient | None = None
) -> list[str]:
    """Available dates (ISO ``YYYY-MM-DD``) for a service at an office."""
    url = f"{REST}/branches/{branch_id}/dates;servicePublicId={service_id}"
    return [d for d in (_value(x, "date") for x in _get(url, client)) if d]


def times(
    branch_id: str,
    service_id: str,
    date: str,
    *,
    client: http.HttpClient | None = None,
) -> list[str]:
    """Available times (``HH:MM``) for a service at an office on a given date."""
    url = f"{REST}/branches/{branch_id}/dates/{date}/times;servicePublicId={service_id}"
    return [t for t in (_value(x, "time") for x in _get(url, client)) if t]


# --- disk snapshot (kept fresh by the host-side warmer; read as a fallback) ---

SNAPSHOT_FILE = "availability.json"


def build_snapshot(*, client: http.HttpClient | None = None, max_dies: int = 3, now=None) -> dict:
    """Walk every office and service and capture their next available slots.

    Used by the host-side warmer to persist a snapshot the tool can fall back to
    when the live Qmatic endpoint is momentarily throttling. A service whose slots
    can't be read right now is simply skipped (the next run picks it up).
    """
    client = client or _client
    stamp = (now or datetime.now)().isoformat(timespec="minutes")
    serveis: list[dict] = []
    for office in branches(client=client):
        for service in services(office["id"], client=client):
            try:
                avail = [
                    {"data": d, "hores": times(office["id"], service["id"], d, client=client)}
                    for d in dates(office["id"], service["id"], client=client)[: max(0, max_dies)]
                ]
            except http.HttpError:
                continue
            serveis.append(
                {
                    "oficina": office["nom"],
                    "servei": service["nom"],
                    "disponibilitat": avail,
                    "primera": avail[0]["data"] if avail else None,
                }
            )
    return {"generat": stamp, "serveis": serveis}


def load_snapshot(data_dir: str, *, opener=open) -> dict | None:
    """Load the warmer's availability snapshot, or ``None`` if absent/invalid."""
    path = os.path.join(data_dir, SNAPSHOT_FILE)
    try:
        with opener(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def cached_lookup(snapshot: dict | None, oficina: str, servei: str) -> dict | None:
    """The snapshot entry matching an office + service query (accent/substring)."""
    if not snapshot:
        return None
    q_office, q_service = _norm(oficina), _norm(servei)
    if not q_office or not q_service:
        return None
    for entry in snapshot.get("serveis", []):
        office_key, service_key = _norm(entry["oficina"]), _norm(entry["servei"])
        office_ok = q_office in office_key or office_key in q_office
        service_ok = q_service in service_key or service_key in q_service
        if office_ok and service_ok:
            return entry
    return None
