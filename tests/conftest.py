"""Shared test helpers: a fake HTTP client and fixture loading."""
from __future__ import annotations

import os
import pathlib

# Point the agenda cache at a path that does not exist, BEFORE importing any pack,
# so tests never read a machine's real rendered cache (they pass explicit paths).
os.environ.setdefault("ANDORRA_AGENDA_CACHE", str(pathlib.Path(__file__).parent / "no_such_agenda_cache.json"))

from andorra_cli.core import http

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def load(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


class FakeClient:
    """Stand-in for :class:`andorra_cli.core.http.HttpClient`."""

    def __init__(self, *, body=None, bodies=None, payload=None, raise_for=None, posts=None, jsons=None):
        self.body = body
        self.bodies = bodies or {}
        self.payload = payload
        self.posts = posts or {}
        self.raise_for = set(raise_for or ())
        self.jsons = jsons or {}
        self.urls: list[str] = []

    def get(self, url, **kwargs):
        self.urls.append(url)
        if url in self.raise_for:
            raise http.HttpError("boom")
        if url in self.bodies:
            return self.bodies[url]
        if self.body is not None:
            return self.body
        raise http.HttpError(f"no stub for {url}")

    def get_text(self, url, **kwargs):
        return self.get(url, **kwargs).decode("utf-8", "replace")

    def post_json(self, url, payload, **kwargs):
        self.urls.append(url)
        for key, value in self.posts.items():
            if key in url:
                return value
        return self.payload

    def get_json(self, url, **kwargs):
        self.urls.append(url)
        if url in self.raise_for:
            raise http.HttpError("boom")
        for key, value in self.jsons.items():
            if key in url:
                if value == "__raise__":
                    raise http.HttpError("boom")
                return value
        return self.payload


class Clock:
    def __init__(self, t=0.0):
        self.t = t

    def __call__(self):
        return self.t
