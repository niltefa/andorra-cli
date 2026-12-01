from __future__ import annotations

from andorra_cli import doctor


def test_all_configured_is_ready():
    rep = doctor.report(
        env={
            "ANDORRA_CLI_DATA": "/data",
            "ANDORRA_AGENDA_CACHE": "/cache.json",
            "ANDORRA_CLI_DOCS_URL": "https://docs",
            "ANDORRA_CLI_MAP_URL": "https://map",
        },
        exists=lambda p: True,
        has_module=lambda name: True,
    )
    status = {c["id"]: c["status"] for c in rep["checks"]}
    assert status["mcp_sdk"] == "ok" and status["data_dir"] == "ok"
    assert status["agenda_cache"] == "ok" and status["farma_data"] == "ok"
    assert status["live_urls"] == "ok" and status["meteo_ip"] == "optional"
    assert rep["ready"] is True and rep["pending_actions"] == 0


def test_nothing_configured_flags_actions():
    rep = doctor.report(env={}, exists=lambda p: False, has_module=lambda name: False)
    status = {c["id"]: c["status"] for c in rep["checks"]}
    assert status["mcp_sdk"] == "action" and status["data_dir"] == "action"
    assert status["agenda_cache"] == "optional" and status["farma_data"] == "optional"
    assert status["live_urls"] == "optional"
    assert rep["ready"] is False and rep["pending_actions"] == 2


def test_agenda_cache_set_but_file_absent_is_optional():
    rep = doctor.report(
        env={"ANDORRA_AGENDA_CACHE": "/nope.json"},
        exists=lambda p: False,
        has_module=lambda name: True,
    )
    status = {c["id"]: c["status"] for c in rep["checks"]}
    assert status["agenda_cache"] == "optional"  # set, but the file is missing


def test_report_uses_real_defaults():
    # No injected deps → reads os.environ, os.path.exists and importlib.
    rep = doctor.report()
    assert isinstance(rep["checks"], list) and len(rep["checks"]) == 6
    assert all({"id", "title", "status", "detail", "fix"} <= c.keys() for c in rep["checks"])
