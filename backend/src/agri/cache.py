"""Optional Redis cache for answers fetched from outside services (weather, satellite, speech).

Only copies of data that can be fetched again are kept here; farmers' data stays in Postgres. The cache can never break
a request: without REDIS_URL it does nothing, and when Redis is slow or down every call returns "not cached" and the
caller fetches as before. After a failure Redis is left alone for a short while so a dead server costs one timeout,
not one per request.
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any

from agri.config import get_settings

log = logging.getLogger(__name__)

PREFIX = "brihi:v1:"  # bump the version when a cached value changes shape
TIMEOUT_S = 0.2
PAUSE_AFTER_FAILURE_S = 30.0

_client: Any = None
_paused_until = 0.0


def _redis():
    global _client
    if time.monotonic() < _paused_until:
        return None
    if _client is None:
        url = get_settings().redis_url
        if not url:
            return None
        import redis
        _client = redis.Redis.from_url(url, socket_timeout=TIMEOUT_S, socket_connect_timeout=TIMEOUT_S)
    return _client


def _failed(e: Exception) -> None:
    global _paused_until
    _paused_until = time.monotonic() + PAUSE_AFTER_FAILURE_S
    log.warning("redis cache unavailable, going on without it for %ss: %s", PAUSE_AFTER_FAILURE_S, e)


def get(key: str) -> bytes | None:
    r = _redis()
    if r is None:
        return None
    try:
        return r.get(PREFIX + key)
    except Exception as e:
        _failed(e)
        return None


def put(key: str, value: bytes, ttl_s: int) -> None:
    r = _redis()
    if r is None:
        return
    try:
        r.set(PREFIX + key, value, ex=ttl_s)
    except Exception as e:
        _failed(e)


def get_many(keys: list[str]) -> list[bytes | None]:
    r = _redis()
    if r is None or not keys:
        return [None] * len(keys)
    try:
        return r.mget([PREFIX + k for k in keys])
    except Exception as e:
        _failed(e)
        return [None] * len(keys)


def put_many(items: list[tuple[str, bytes, int]]) -> None:
    """(key, value, ttl_s) triples written in one round trip."""
    r = _redis()
    if r is None or not items:
        return
    try:
        pipe = r.pipeline(transaction=False)
        for key, value, ttl_s in items:
            pipe.set(PREFIX + key, value, ex=ttl_s)
        pipe.execute()
    except Exception as e:
        _failed(e)


def get_json(key: str) -> Any | None:
    raw = get(key)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except ValueError:  # a damaged entry is just a miss
        return None


def put_json(key: str, value: Any, ttl_s: int) -> None:
    put(key, json.dumps(value, default=str).encode(), ttl_s)
