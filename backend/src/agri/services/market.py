"""Sell now or keep the paddy: the arithmetic, plus how far prices have tended to move.

The price data is the WFP monthly RETAIL COARSE RICE series, not paddy, so only its percentage changes are used, on
the price the farmer enters. That paddy moves in step with rice is our assumption. The model (ml/train_price_model.py)
did not beat "the price stays the same" in backtests: it is shown as a range of likely movement, never as a forecast
of direction.
"""
from __future__ import annotations

import csv
import json
import math
import statistics
from functools import lru_cache
from pathlib import Path

from agri.services.errors import Unprocessable

DATA = Path(__file__).resolve().parents[3] / "data"
CSV = DATA / "market" / "wfp_rice_coarse.csv"
MODEL = DATA / "model" / "price_model.json"
QUANTILES = {"low": 0.1, "expected": 0.5, "high": 0.9}
MAUND_KG = 40
HISTORY_MONTHS = 60


@lru_cache
def history() -> list[dict]:
    """National median taka per kg for each month, oldest first."""
    months: dict[str, list[float]] = {}
    with open(CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            months.setdefault(r["date"][:7], []).append(float(r["taka_per_kg"]))
    return [{"month": m, "taka_per_kg": round(statistics.median(v), 1)} for m, v in sorted(months.items())]


def overview() -> dict:
    report = json.loads(MODEL.read_text()) if MODEL.exists() else None
    return {"commodity": "coarse rice, retail", "source": "WFP / HDX (CC BY-IGO)", "until": history()[-1]["month"],
            "history": history()[-HISTORY_MONTHS:], "model": report}


@lru_cache
def _models():
    if not MODEL.exists():
        return None
    import lightgbm as lgb

    return {name: lgb.Booster(model_file=str(DATA / "model" / f"price_{name}.txt")) for name in QUANTILES}


def movement(month: int, ahead: int) -> dict[str, float] | None:
    """Price ratio (later / now) from calendar month `month` (1-12), `ahead` months on."""
    models = _models()
    if not models:
        return None
    values = sorted(float(models[n].predict([[month - 1, ahead]])[0]) for n in QUANTILES)
    return {name: math.exp(v) for name, v in zip(QUANTILES, values)}


def explain(month: int, ahead: int) -> list[dict] | None:
    """SHAP values of the middle model, as percentage effects that multiply into its price ratio."""
    models = _models()
    if not models:
        return None
    month_share, ahead_share, base = models["expected"].predict([[month - 1, ahead]], pred_contrib=True)[0]
    return [{"factor": f, "pct": round(math.expm1(float(v)) * 100, 2)}
            for f, v in (("usual", base), ("month", month_share), ("ahead", ahead_share))]


def decide(price: float, cost_per_maund: float | None, months: int, storage: float, loss_pct: float,
           interest_pct: float, month: int) -> dict:
    """Taka per maund throughout. `needed` is the later price that leaves the farmer as well off as selling today."""
    kept = 1 - loss_pct / 100 * months
    if kept <= 0:
        raise Unprocessable("too_much_loss")
    needed = (price + storage * months + price * interest_pct / 100 * months) / kept
    ratios = movement(month, months)
    later = {k: round(price * v) for k, v in ratios.items()} if ratios else None
    if later is None:
        verdict = "no_model"
    elif later["high"] < needed:
        verdict = "sell"
    elif later["low"] > needed:
        verdict = "keep"
    else:
        verdict = "unsure"
    return {"why": explain(month, months), "price": price, "months": months, "needed": round(needed), "later": later, "verdict": verdict,
            "cost_per_maund": cost_per_maund,
            "margin_now": round(price - cost_per_maund) if cost_per_maund else None}
