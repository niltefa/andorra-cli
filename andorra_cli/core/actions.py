"""The gated write/action layer — how Andorra CLI *does* things, safely.

Reading data is harmless; paying a tax, booking a table or filing a procedure is
not. Those go through :class:`ActionRegistry`, which enforces four guarantees on
every action, regardless of which pack registered it:

1. **Scope** — the action's scope must be explicitly enabled by the operator.
2. **Dry-run first** — unless real execution is explicitly requested, the action
   is simulated and nothing happens outside.
3. **Human confirmation** — a real run requires an affirmative confirmer; there
   is no silent money movement or submission.
4. **Audit** — every attempt (allowed, denied, simulated, executed) is recorded.

Credentials (digital certificate, card, logins) are never stored here and never
pass through the agent's context: a handler reads them from the operator's own
local vault at execution time. This module only orchestrates and records.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable


class ActionError(Exception):
    """Base class for action-layer failures."""


class UnknownAction(ActionError):
    """No handler is registered under the requested name."""


class ScopeDenied(ActionError):
    """The action's scope is not enabled."""


class ConfirmationRequired(ActionError):
    """A real (non-dry-run) action was not confirmed by a human."""


class Risk(str, Enum):
    """How consequential an action is, surfaced to the confirmer."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True, slots=True)
class ActionRequest:
    """A request to perform a side-effecting action."""

    name: str
    params: dict = field(default_factory=dict)
    risk: Risk = Risk.MEDIUM
    cost_eur: float | None = None
    summary: str = ""

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "params": dict(self.params),
            "risk": self.risk.value,
            "cost_eur": self.cost_eur,
            "summary": self.summary,
        }


@dataclass(frozen=True, slots=True)
class ActionResult:
    """The outcome of an action (or of its simulation)."""

    name: str
    ok: bool
    dry_run: bool
    detail: str = ""
    receipt: dict | None = None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "ok": self.ok,
            "dry_run": self.dry_run,
            "detail": self.detail,
            "receipt": self.receipt,
        }


class AuditLog:
    """Append-only record of action attempts."""

    def __init__(
        self,
        sink: Callable[[str], None] | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._sink = sink
        self._clock = clock
        self.entries: list[dict] = []

    def record(self, entry: dict) -> dict:
        """Store *entry* (stamped with a timestamp) and echo it to the sink."""
        stamped = {"ts": self._clock(), **entry}
        self.entries.append(stamped)
        if self._sink is not None:
            self._sink(json.dumps(stamped, ensure_ascii=False, sort_keys=True))
        return stamped


Handler = Callable[[ActionRequest], ActionResult]
Confirmer = Callable[[ActionRequest], bool]


class ActionRegistry:
    """Registers side-effecting handlers and runs them under the four guards."""

    def __init__(
        self,
        *,
        enabled_scopes: frozenset[str] | set[str] | None = None,
        confirmer: Confirmer | None = None,
        audit: AuditLog | None = None,
        dry_run: bool = True,
    ) -> None:
        self._handlers: dict[str, tuple[str, Handler]] = {}
        self._scopes: set[str] = set(enabled_scopes or ())
        self._confirmer = confirmer
        self._audit = audit or AuditLog()
        self._dry_run = dry_run

    @property
    def audit(self) -> AuditLog:
        return self._audit

    def register(self, name: str, scope: str, handler: Handler) -> None:
        """Register *handler* under *name*, guarded by *scope*."""
        self._handlers[name] = (scope, handler)

    def available(self) -> list[str]:
        """Names of all registered actions, sorted."""
        return sorted(self._handlers)

    def enable_scope(self, scope: str) -> None:
        self._scopes.add(scope)

    def execute(self, request: ActionRequest, *, dry_run: bool | None = None) -> ActionResult:
        """Run *request* through scope, dry-run, confirmation and audit guards."""
        effective_dry = self._dry_run if dry_run is None else dry_run

        entry = self._handlers.get(request.name)
        if entry is None:
            self._audit.record({"action": request.name, "event": "unknown"})
            raise UnknownAction(f"no such action: {request.name!r}")
        scope, handler = entry

        if scope not in self._scopes:
            self._audit.record(
                {"action": request.name, "scope": scope, "event": "scope_denied"}
            )
            raise ScopeDenied(f"scope {scope!r} is not enabled for {request.name!r}")

        if effective_dry:
            self._audit.record({"action": request.name, "event": "dry_run"})
            return ActionResult(
                name=request.name,
                ok=True,
                dry_run=True,
                detail="dry-run: validated but not executed",
                receipt={"would_run": request.to_dict()},
            )

        if self._confirmer is None or not self._confirmer(request):
            self._audit.record({"action": request.name, "event": "confirmation_denied"})
            raise ConfirmationRequired(
                f"action {request.name!r} requires explicit confirmation"
            )

        result = handler(request)
        self._audit.record(
            {"action": request.name, "event": "executed", "ok": result.ok}
        )
        return result
