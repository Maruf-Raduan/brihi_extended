"""The Redis cache: off without REDIS_URL, never breaks a request when Redis is down, and saves outside calls when on.
No database or network: Redis is faked with fakeredis and the outside services with monkeypatched functions."""
import time
from datetime import date, timedelta

import fakeredis
import pytest

from agri import cache
from agri.config import get_settings
from agri.services import satellite, speech
from agri.weather import openmeteo
from tests.test_openmeteo import FakeResponse


@pytest.fixture
def fake_redis(monkeypatch):
    r = fakeredis.FakeRedis()
    monkeypatch.setattr(cache, "_client", r)
    monkeypatch.setattr(cache, "_paused_until", 0.0)
    return r


@pytest.fixture
def no_redis(monkeypatch):
    monkeypatch.setattr(cache, "_client", None)
    monkeypatch.setattr(cache, "_paused_until", 0.0)
    monkeypatch.setenv("REDIS_URL", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_without_redis_url_nothing_is_cached(no_redis):
    cache.put("k", b"v", 60)
    assert cache.get("k") is None
    assert cache.get_many(["a", "b"]) == [None, None]


def test_redis_down_is_a_quick_miss_and_then_left_alone(monkeypatch):
    monkeypatch.setattr(cache, "_client", None)
    monkeypatch.setattr(cache, "_paused_until", 0.0)
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:1/0")  # nothing listens on port 1
    get_settings.cache_clear()
    try:
        started = time.monotonic()
        assert cache.get("k") is None
        cache.put("k", b"v", 60)  # must not raise
        assert time.monotonic() - started < 2
        assert cache._paused_until > time.monotonic()  # later calls skip Redis entirely
        assert cache.get_json("k") is None
    finally:
        get_settings.cache_clear()


def test_json_round_trip(fake_redis):
    cache.put_json("j", {"a": [1, 2.5, "x"]}, 60)
    assert cache.get_json("j") == {"a": [1, 2.5, "x"]}
    assert fake_redis.ttl(cache.PREFIX + "j") > 0


def test_season_replay_fetches_only_the_days_not_cached(fake_redis, monkeypatch):
    today = date.today()
    start, end = today - timedelta(days=40), today
    calls = []

    def fake_get(url, params, timeout):
        a, b = date.fromisoformat(params["start_date"]), date.fromisoformat(params["end_date"])
        calls.append((a, b))
        return FakeResponse([(a + timedelta(days=i), False) for i in range((b - a).days + 1)])

    monkeypatch.setattr(openmeteo.httpx, "get", fake_get)
    first = openmeteo.OpenMeteo().daily(24.6, 90.4, start, end)
    assert len(first) == 41 and calls == [(start, end)]

    # the newest days expire first; then only they are fetched again
    for d in range(4):
        fake_redis.delete(cache.PREFIX + openmeteo._key(24.6, 90.4, today - timedelta(days=d)))
    calls.clear()
    second = openmeteo.OpenMeteo().daily(24.6, 90.4, start, end)
    assert second == first
    assert calls == [(today - timedelta(days=3), today)]

    old = fake_redis.ttl(cache.PREFIX + openmeteo._key(24.6, 90.4, start))
    new = fake_redis.ttl(cache.PREFIX + openmeteo._key(24.6, 90.4, today))
    assert old > 24 * 3600 >= new > 0


def test_weather_works_as_before_without_redis(no_redis, monkeypatch):
    today = date.today()
    monkeypatch.setattr(openmeteo.httpx, "get", lambda url, params, timeout: FakeResponse([(today, False)]))
    assert list(openmeteo.OpenMeteo().daily(24.6, 90.4, today, today)) == [today]


def test_satellite_points_survive_a_restart(fake_redis, monkeypatch):
    calls = []

    def fetch(lat, lon, area, today):
        calls.append(today)
        return ({"date": "2026-11-01", "ndvi": 0.61, "ndwi": -0.2, "item": "S2A_x"},)

    monkeypatch.setattr(satellite, "_fetch_points", fetch)
    day = date(2026, 12, 14)
    satellite.fetch_points.cache_clear()
    first = satellite.fetch_points(24.6, 90.4, 33.0, day)
    satellite.fetch_points.cache_clear()  # what a restart does to the in-memory cache
    assert satellite.fetch_points(24.6, 90.4, 33.0, day) == first
    assert calls == [day]
    satellite.fetch_points.cache_clear()


def test_speech_is_not_synthesized_twice(fake_redis, monkeypatch):
    calls = []
    monkeypatch.setattr(speech, "_synthesize", lambda text: calls.append(text) or b"RIFFwav")
    speech.synthesize.cache_clear()
    assert speech.synthesize("সেচ দিন") == b"RIFFwav"
    speech.synthesize.cache_clear()
    assert speech.synthesize("সেচ দিন") == b"RIFFwav"
    assert calls == ["সেচ দিন"]
    speech.synthesize.cache_clear()
