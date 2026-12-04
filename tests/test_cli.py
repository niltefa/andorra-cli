from __future__ import annotations

import json

from andorra_cli import cli
from andorra_cli.packs import events, news
from tests.conftest import FakeClient, load


def test_news_command(capsys):
    client = FakeClient(bodies={news.SOURCES["bondia"].url: load("bondia_sample.xml")})
    assert cli.main(["news", "--source", "bondia", "--limit", "1"], client=client) == 0
    assert "•" in capsys.readouterr().out


def test_json_output_tramits(capsys):
    assert cli.main(["--json", "tramits", "--category", "Impostos"]) == 0
    assert json.loads(capsys.readouterr().out)


def test_bopa_command_dict(capsys):
    from tests.test_bopa import PAYLOAD as BOPA

    assert cli.main(["bopa", "pressupost"], client=FakeClient(payload=BOPA)) == 0
    assert "Edicte" in capsys.readouterr().out


def test_bopa_command_index_unavailable(capsys):
    from andorra_cli.packs import bopa

    client = FakeClient(jsons={bopa.API_URL: "__raise__"})
    assert cli.main(["bopa", "llei del joc"], client=client) == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert "no està disponible" in out.err
    assert "https://www.bopa.ad/Documents?search=llei%20del%20joc" in out.err


def test_bopa_command_index_unavailable_json(capsys):
    from andorra_cli.packs import bopa

    client = FakeClient(jsons={bopa.API_URL: "__raise__"})
    assert cli.main(["--json", "bopa", "llei del joc"], client=client) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["disponible"] is False and result["font_oficial"] == "https://www.bopa.ad/"
    assert result["cerca_oficial"] == "https://www.bopa.ad/Documents?search=llei%20del%20joc"


def test_bopa_command_no_results(capsys):
    empty = {"items": [], "total": 0, "facets": {}}
    assert cli.main(["bopa", "res de res"], client=FakeClient(payload=empty)) == 0
    assert capsys.readouterr().out == "Cap resultat.\n"


def test_events_and_places_commands(capsys):
    eclient = FakeClient(
        bodies={
            events.SOURCES["setmana"].url: load("agenda_sample.xml"),
            events.SOURCES["avui"].url: b"<rss><channel></channel></rss>",
        }
    )
    assert cli.main(["events", "--parish", "Encamp"], client=eclient) == 0
    pclient = FakeClient(payload={"elements": [{"lat": 1, "lon": 2, "tags": {"name": "Bar"}}]})
    assert cli.main(["places", "--kind", "bar"], client=pclient) == 0
    capsys.readouterr()


def test_format_fallbacks():
    from andorra_cli.cli import _format

    assert _format({}) == "• ?"


def test_no_command_prints_help(capsys):
    assert cli.main([]) == 1
    assert "usage" in capsys.readouterr().out.lower()


def test_doctor_command_text_and_json(capsys):
    assert cli.main(["doctor"]) == 0
    text = capsys.readouterr().out
    assert "configuraci" in text.lower()  # header printed
    assert cli.main(["--json", "doctor"]) == 0
    import json as _json

    assert "checks" in _json.loads(capsys.readouterr().out)


def test_print_doctor_both_outcomes(capsys):
    from andorra_cli.cli import _print_doctor

    _print_doctor(
        {
            "ready": True,
            "pending_actions": 0,
            "checks": [
                {"title": "A", "status": "ok", "detail": "d", "fix": "f"},
                {"title": "B", "status": "optional", "detail": "d", "fix": "f"},
                {"title": "C", "status": "weird", "detail": "d", "fix": "f"},  # unknown mark
            ],
        }
    )
    assert "Tot a punt" in capsys.readouterr().out
    _print_doctor({"ready": False, "pending_actions": 2, "checks": [
        {"title": "X", "status": "action", "detail": "d", "fix": "f"},
    ]})
    assert "acció" in capsys.readouterr().out
