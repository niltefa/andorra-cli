"""A small, dependency-free HTTP client with the safety policy baked in.

Every request is:
  * **allowlisted** — the host must be in :data:`config.ALLOWED_DOMAINS`;
  * **rate-limited** — at most one request per host per ``min_interval``;
  * **cached** — identical URLs are served from memory within the TTL;
  * **identified** — a truthful, contactable User-Agent is always sent.

All I/O and the clock are injectable, so the whole module is testable offline.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Callable
from urllib.parse import urlparse

from . import config


class HttpError(Exception):
    """A request failed (network error, HTTP error status, or bad response)."""


class NotAllowed(HttpError):
    """The target host is not in the outbound allowlist."""


class HttpClient:
    """Cached, rate-limited, allowlisted GET client over the standard library."""

    def __init__(
        self,
        *,
        opener: Callable | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        user_agent: str = config.USER_AGENT,
        timeout: float = config.HTTP_TIMEOUT,
        cache_ttl: int = config.CACHE_TTL,
        min_interval: float = config.MIN_REQUEST_INTERVAL,
    ) -> None:
        self._opener = opener or urllib.request.urlopen
        self._clock = clock
        self._sleep = sleep
        self._ua = user_agent
        self._timeout = timeout
        self._ttl = cache_ttl
        self._min_interval = min_interval
        self._cache: dict[str, tuple[float, bytes]] = {}
        self._last: dict[str, float] = {}

    def get(
        self,
        url: str,
        *,
        ttl: int | None = None,
        headers: dict[str, str] | None = None,
    ) -> bytes:
        """Fetch *url* and return the raw body, honoring cache and rate limits."""
        ttl = self._ttl if ttl is None else ttl
        host = urlparse(url).hostname or ""
        if not config.host_allowed(host):
            raise NotAllowed(f"host not in allowlist: {host!r}")

        cached = self._cache.get(url)
        if cached is not None and cached[0] > self._clock():
            return cached[1]

        last = self._last.get(host)
        if last is not None:
            wait = self._min_interval - (self._clock() - last)
            if wait > 0:
                self._sleep(wait)

        request_headers = {"User-Agent": self._ua}
        if headers:
            request_headers.update(headers)
        req = urllib.request.Request(url, headers=request_headers)
        try:
            response = self._opener(req, timeout=self._timeout)
            data = response.read()
        except urllib.error.HTTPError as exc:
            raise HttpError(f"HTTP {exc.code} for {url}") from exc
        except urllib.error.URLError as exc:
            raise HttpError(f"network error for {url}: {exc.reason}") from exc
        except (TimeoutError, OSError) as exc:  # read timeout / socket error (not URLError)
            raise HttpError(f"network error for {url}: {exc}") from exc

        self._last[host] = self._clock()
        if ttl > 0:
            self._cache[url] = (self._clock() + ttl, data)
        return data

    def get_text(self, url: str, *, encoding: str = "utf-8", **kwargs) -> str:
        """Fetch *url* and decode it as text."""
        return self.get(url, **kwargs).decode(encoding, errors="replace")

    def get_json(self, url: str, **kwargs):
        """Fetch *url* and parse it as JSON."""
        try:
            return json.loads(self.get(url, **kwargs))
        except json.JSONDecodeError as exc:
            raise HttpError(f"invalid JSON from {url}: {exc}") from exc

    def post_json(self, url: str, payload, *, headers: dict[str, str] | None = None):
        """POST *payload* as JSON and parse the JSON response (never cached)."""
        host = urlparse(url).hostname or ""
        if not config.host_allowed(host):
            raise NotAllowed(f"host not in allowlist: {host!r}")
        data = json.dumps(payload).encode("utf-8")
        request_headers = {"User-Agent": self._ua, "Content-Type": "application/json"}
        if headers:
            request_headers.update(headers)
        req = urllib.request.Request(url, data=data, headers=request_headers)
        try:
            response = self._opener(req, timeout=self._timeout)
            body = response.read()
        except urllib.error.HTTPError as exc:
            raise HttpError(f"HTTP {exc.code} for {url}") from exc
        except urllib.error.URLError as exc:
            raise HttpError(f"network error for {url}: {exc.reason}") from exc
        except (TimeoutError, OSError) as exc:  # read timeout / socket error (not URLError)
            raise HttpError(f"network error for {url}: {exc}") from exc
        try:
            return json.loads(body)
        except json.JSONDecodeError as exc:
            raise HttpError(f"invalid JSON from {url}: {exc}") from exc


#: Process-wide default client. Packs use these thin wrappers by default and
#: tests inject their own :class:`HttpClient` (or a fake ``fetch``) instead.
default_client = HttpClient()


def get(url: str, **kwargs) -> bytes:
    """Fetch *url* with the shared default client."""
    return default_client.get(url, **kwargs)


def get_text(url: str, **kwargs) -> str:
    """Fetch and decode *url* with the shared default client."""
    return default_client.get_text(url, **kwargs)


def get_json(url: str, **kwargs):
    """Fetch and JSON-parse *url* with the shared default client."""
    return default_client.get_json(url, **kwargs)


def post_json(url: str, payload, **kwargs):
    """POST JSON and parse the response with the shared default client."""
    return default_client.post_json(url, payload, **kwargs)
