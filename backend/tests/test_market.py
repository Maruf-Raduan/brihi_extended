import pytest

from agri.services import market
from agri.services.errors import Unprocessable


def test_the_price_needed_covers_storage_loss_and_interest():
    out = market.decide(1000, 900, months=2, storage=20, loss_pct=1, interest_pct=1, month=12)
    assert out["needed"] == round((1000 + 40 + 20) / 0.98) and out["margin_now"] == 100
    assert out["later"]["low"] <= out["later"]["expected"] <= out["later"]["high"]


def test_a_verdict_is_given_only_when_the_whole_range_agrees(monkeypatch):
    monkeypatch.setattr(market, "movement", lambda month, ahead: {"low": 0.95, "expected": 1.0, "high": 1.05})
    ask = lambda storage: market.decide(1000, None, 1, storage, 0, 0, 1)["verdict"]
    assert (ask(100), ask(0), ask(30)) == ("sell", "unsure", "unsure")
    monkeypatch.setattr(market, "movement", lambda month, ahead: {"low": 1.1, "expected": 1.2, "high": 1.3})
    assert ask(0) == "keep"


def test_impossible_losses_are_refused():
    with pytest.raises(Unprocessable):
        market.decide(1000, None, 3, 0, 40, 0, 1)


def test_the_history_is_monthly_and_ordered():
    months = [h["month"] for h in market.overview()["history"]]
    assert months == sorted(set(months)) and months[-1] == "2026-07"
