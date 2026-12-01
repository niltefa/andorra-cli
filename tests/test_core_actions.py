from __future__ import annotations

import pytest

from andorra_cli.core.actions import (
    ActionRegistry,
    ActionRequest,
    ActionResult,
    AuditLog,
    ConfirmationRequired,
    Risk,
    ScopeDenied,
    UnknownAction,
)


def _ok_handler(request):
    return ActionResult(name=request.name, ok=True, dry_run=False, detail="done")


def test_request_and_result_to_dict():
    req = ActionRequest(name="x", params={"a": 1}, risk=Risk.HIGH, cost_eur=5.0, summary="s")
    assert req.to_dict() == {
        "name": "x",
        "params": {"a": 1},
        "risk": "high",
        "cost_eur": 5.0,
        "summary": "s",
    }
    res = ActionResult(name="x", ok=True, dry_run=True, detail="d", receipt={"r": 1})
    assert res.to_dict()["receipt"] == {"r": 1}


def test_audit_log_with_and_without_sink():
    plain = AuditLog(clock=lambda: 1.0)
    entry = plain.record({"event": "e"})
    assert entry == {"ts": 1.0, "event": "e"}

    seen = []
    with_sink = AuditLog(sink=seen.append, clock=lambda: 2.0)
    with_sink.record({"event": "f"})
    assert seen and "f" in seen[0]


def _registry(**kwargs):
    return ActionRegistry(**kwargs)


def test_unknown_action():
    reg = _registry(enabled_scopes={"s"})
    with pytest.raises(UnknownAction):
        reg.execute(ActionRequest(name="nope"))
    assert reg.audit.entries[-1]["event"] == "unknown"


def test_scope_denied():
    reg = _registry()
    reg.register("a", "s", _ok_handler)
    with pytest.raises(ScopeDenied):
        reg.execute(ActionRequest(name="a"))
    assert reg.audit.entries[-1]["event"] == "scope_denied"


def test_dry_run_default():
    reg = _registry(enabled_scopes={"s"})
    reg.register("a", "s", _ok_handler)
    res = reg.execute(ActionRequest(name="a", params={"p": 1}))
    assert res.dry_run is True
    assert res.receipt == {"would_run": ActionRequest(name="a", params={"p": 1}).to_dict()}
    assert reg.audit.entries[-1]["event"] == "dry_run"


def test_confirmation_required_when_no_confirmer():
    reg = _registry(enabled_scopes={"s"}, dry_run=False)
    reg.register("a", "s", _ok_handler)
    with pytest.raises(ConfirmationRequired):
        reg.execute(ActionRequest(name="a"))
    assert reg.audit.entries[-1]["event"] == "confirmation_denied"


def test_confirmation_denied_by_confirmer():
    reg = _registry(enabled_scopes={"s"}, dry_run=False, confirmer=lambda r: False)
    reg.register("a", "s", _ok_handler)
    with pytest.raises(ConfirmationRequired):
        reg.execute(ActionRequest(name="a"))


def test_executes_when_confirmed_and_available_and_scope():
    reg = _registry(confirmer=lambda r: True)
    reg.enable_scope("s")
    reg.register("a", "s", _ok_handler)
    assert reg.available() == ["a"]
    res = reg.execute(ActionRequest(name="a"), dry_run=False)
    assert res.ok and res.dry_run is False
    assert reg.audit.entries[-1]["event"] == "executed"
