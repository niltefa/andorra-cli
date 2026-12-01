"""Watch engine — standing criteria that fire when new matching items appear.

This is what powers "avísa'm quan surti un lloguer de 2 habitacions a Encamp per
sota de 1.200 €". It is source-agnostic: feed it any items (housing listings,
auctions, BOPA hits, events) and it notifies once per newly-seen match. Matching
and de-duplication are pure and fully testable; notification is injected.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Iterable


@dataclass(frozen=True, slots=True)
class Criterion:
    """A single predicate over a field of an item."""

    field: str
    op: str  # one of: contains, eq, lte, gte
    value: Any


def _get(item: Any, field: str) -> Any:
    if isinstance(item, dict):
        return item.get(field)
    return getattr(item, field, None)


def _num(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def test(value: Any, op: str, target: Any) -> bool:
    """Evaluate a single predicate."""
    if op == "contains":
        return value is not None and str(target).lower() in str(value).lower()
    if op == "eq":
        return value == target
    if op == "lte":
        num = _num(value)
        return num is not None and num <= target
    if op == "gte":
        num = _num(value)
        return num is not None and num >= target
    raise ValueError(f"unknown operator: {op!r}")


def matches(item: Any, criteria: Iterable[Criterion]) -> bool:
    """True if *item* satisfies every criterion."""
    return all(test(_get(item, c.field), c.op, c.value) for c in criteria)


@dataclass
class Watch:
    """A named standing query with memory of what it has already reported."""

    name: str
    criteria: tuple[Criterion, ...]
    key: Callable[[Any], str]
    seen: set[str] = field(default_factory=set)


def run(watch: Watch, items: Iterable[Any], *, notify: Callable[[Watch, Any], None]) -> list[Any]:
    """Match *items*, notify once per newly-seen match, and return the new ones."""
    fresh: list[Any] = []
    for item in items:
        if not matches(item, watch.criteria):
            continue
        identity = watch.key(item)
        if identity in watch.seen:
            continue
        watch.seen.add(identity)
        fresh.append(item)
        notify(watch, item)
    return fresh
