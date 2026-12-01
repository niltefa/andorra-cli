from __future__ import annotations

import urllib.error

import pytest

from andorra_cli.core import config, http
from tests.conftest import Clock, FakeClient


class FakeResponse:
    def __init__(self, data: bytes):
        self._data = data

    def read(self) -> bytes:
        return self._data


def make_opener(data=b"ok", *, http_error=False, url_error=False):
    def opener(req, timeout=None):
        if http_error:
            raise urllib.error.HTTPError(req.full_url, 404, "nf", {}, None)
        if url_error:
            raise urllib.error.URLError("down")
        return FakeResponse(data)

    return opener


ALLOWED = "https://www.bondia.ad/rss.xml"
ALLOWED2 = "https://www.bondia.ad/other"


def test_not_allowed_host():
    client = http.HttpClient(opener=make_opener())
    with pytest.raises(http.NotAllowed):
        client.get("https://evil.example.com/x")


def test_get_caches_within_ttl():
    calls = []

    def opener(req, timeout=None):
        calls.append(req.full_url)
        return FakeResponse(b"body")

    clock = Clock(100.0)
    client = http.HttpClient(opener=opener, clock=clock, cache_ttl=300)
    assert client.get(ALLOWED) == b"body"
    assert client.get(ALLOWED) == b"body"  # served from cache
    assert len(calls) == 1


def test_get_no_cache_when_ttl_zero():
    calls = []

    def opener(req, timeout=None):
        calls.append(req.full_url)
        return FakeResponse(b"x")

    client = http.HttpClient(opener=opener, cache_ttl=0, min_interval=0)
    client.get(ALLOWED, ttl=0)
    client.get(ALLOWED, ttl=0)
    assert len(calls) == 2


def test_rate_limit_waits_then_not():
    sleeps = []
    clock = Clock(0.0)
    client = http.HttpClient(
        opener=make_opener(),
        clock=clock,
        sleep=sleeps.append,
        cache_ttl=0,
        min_interval=1.0,
    )
    client.get(ALLOWED, ttl=0)  # first, records last request
    client.get(ALLOWED2, ttl=0)  # same host, clock unchanged -> must wait
    assert sleeps and sleeps[0] == pytest.approx(1.0)

    sleeps.clear()
    clock.t = 100.0  # plenty of time passed -> no wait
    client.get(ALLOWED, ttl=0)
    assert sleeps == []


def test_http_error_wrapped():
    client = http.HttpClient(opener=make_opener(http_error=True))
    with pytest.raises(http.HttpError):
        client.get(ALLOWED)


def test_url_error_wrapped():
    client = http.HttpClient(opener=make_opener(url_error=True))
    with pytest.raises(http.HttpError):
        client.get(ALLOWED)


def test_get_text_and_custom_headers():
    client = http.HttpClient(opener=make_opener(data="niño".encode("utf-8")))
    assert client.get_text(ALLOWED, headers={"X": "1"}) == "niño"


def test_get_json_valid_and_invalid():
    client = http.HttpClient(opener=make_opener(data=b'{"a": 1}'))
    assert client.get_json(ALLOWED) == {"a": 1}

    bad = http.HttpClient(opener=make_opener(data=b"not json"))
    with pytest.raises(http.HttpError):
        bad.get_json(ALLOWED)


def test_module_level_wrappers(monkeypatch):
    fake = FakeClient(body=b"data", payload={"k": "v"})
    monkeypatch.setattr(http, "default_client", fake)
    assert http.get(ALLOWED) == b"data"
    assert http.get_text(ALLOWED) == "data"
    assert http.get_json(ALLOWED) == {"k": "v"}


def test_post_json_not_allowed():
    with pytest.raises(http.NotAllowed):
        http.HttpClient(opener=make_opener()).post_json("https://evil.example.com/x", {"a": 1})


def test_post_json_success_with_headers():
    client = http.HttpClient(opener=make_opener(data=b'{"ok": true}'))
    assert client.post_json(ALLOWED, {"a": 1}, headers={"X": "1"}) == {"ok": True}


def test_post_json_http_and_url_errors():
    with pytest.raises(http.HttpError):
        http.HttpClient(opener=make_opener(http_error=True)).post_json(ALLOWED, {})
    with pytest.raises(http.HttpError):
        http.HttpClient(opener=make_opener(url_error=True)).post_json(ALLOWED, {})


def test_post_json_invalid_body():
    with pytest.raises(http.HttpError):
        http.HttpClient(opener=make_opener(data=b"not json")).post_json(ALLOWED, {})


def test_module_post_json(monkeypatch):
    fake = FakeClient(payload={"k": 1})
    monkeypatch.setattr(http, "default_client", fake)
    assert http.post_json(ALLOWED, {"a": 1}) == {"k": 1}


def test_host_allowed_edges():
    assert config.host_allowed("www.bondia.ad")
    assert config.host_allowed("bondia.ad")
    assert not config.host_allowed("")
    assert not config.host_allowed("notbondia.ad")
    assert not config.host_allowed("bondia.ad.evil.com")


def test_dedicated_overpass_host(monkeypatch):
    monkeypatch.delenv("ANDORRA_OVERPASS_URL", raising=False)
    assert config._dedicated_overpass_hosts() == set()
    monkeypatch.setenv("ANDORRA_OVERPASS_URL", "http://127.0.0.1:12345/api/interpreter")
    assert config._dedicated_overpass_hosts() == {"127.0.0.1"}
    monkeypatch.setenv("ANDORRA_OVERPASS_URL", "   ")  # blank -> none
    assert config._dedicated_overpass_hosts() == set()


def test_timeout_wrapped_get_and_post():
    def opener(req, timeout=None):
        raise TimeoutError("read operation timed out")

    client = http.HttpClient(opener=opener, min_interval=0)
    with pytest.raises(http.HttpError):
        client.get(ALLOWED)
    with pytest.raises(http.HttpError):
        client.post_json(ALLOWED, {"a": 1})
