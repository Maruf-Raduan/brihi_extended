"""Open-Meteo provider without network: a season that starts before the forecast API's ~2-month past window
gets its early days from the archive API."""
from datetime import date, timedelta

from agri.weather import openmeteo


class FakeResponse:
    def __init__(self, days):
        self.days = days

    def raise_for_status(self):
        pass

    def json(self):
        keys = openmeteo.DAILY.split(",")
        return {"daily": {"time": [d.isoformat() for d, _ in self.days],
                          **{k: [None if missing else 1.0 for _, missing in self.days] for k in keys}}}


def test_missing_forecast_days_are_filled_from_the_archive(monkeypatch):
    today = date.today()
    start, end = today - timedelta(days=70), today
    forecast_from = today - timedelta(days=63)  # the forecast API returns nulls before this
    calls = []

    def fake_get(url, params, timeout):
        a, b = date.fromisoformat(params["start_date"]), date.fromisoformat(params["end_date"])
        calls.append(("archive" if "archive" in url else "forecast", a, b))
        days = [a + timedelta(days=i) for i in range((b - a).days + 1)]
        if "archive" in url:
            assert b < today, "the archive has no data for today"
            return FakeResponse([(d, False) for d in days])
        return FakeResponse([(d, d < forecast_from) for d in days])

    monkeypatch.setattr(openmeteo.httpx, "get", fake_get)
    out = openmeteo.OpenMeteo().daily(24.6, 90.4, start, end)
    assert len(out) == (end - start).days + 1
    assert calls[0][0] == "forecast" and calls[1] == ("archive", start, forecast_from - timedelta(days=1))
