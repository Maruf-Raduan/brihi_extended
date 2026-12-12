"""Next season's cost per decimal, from LightGBM quantile models trained by ml/train_cost_model.py.

The training data is SYNTHETIC: the figures in TYPICAL and the way costs grow were assumed by us, not surveyed. The
model therefore shows how the pipeline works; it has learned nothing about real farms and must be retrained on real
records before its numbers are trusted.
"""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

SEASONS = ("Aus", "Aman", "Boro")
CATEGORIES = ("seed", "fertilizer", "pesticide", "irrigation", "labor", "land_prep", "transport", "other")
TARGETS = (*CATEGORIES, "total")
MODEL_DIR = Path(__file__).resolve().parents[3] / "data" / "model"
QUANTILES = {"low": 0.1, "expected": 0.5, "high": 0.9}

# assumed cost in taka per decimal (seed, fertilizer, pesticide, irrigation, labor, land prep, transport, other)
TYPICAL = {
    "Aus": (20, 70, 20, 40, 180, 45, 15, 15),
    "Aman": (22, 85, 25, 35, 200, 50, 18, 15),
    "Boro": (25, 115, 30, 140, 220, 55, 20, 18),
}


def typical(season: str, target: str) -> float:
    row = TYPICAL[season]
    return float(sum(row) if target == "total" else row[CATEGORIES.index(target)])


def features(season: str, target: str, area_decimal: float, history: list[float]) -> tuple[list[float], float]:
    """Model inputs, plus the anchor the model's ratio is multiplied by. `history` is cost per decimal for this target
    in earlier seasons of the same name, oldest first. Predicting a ratio lets the trees carry on past seen prices."""
    base = typical(season, target)
    anchor = history[-1] if history and history[-1] > 0 else base
    mean = sum(history) / len(history) if history else anchor
    row = [SEASONS.index(season), TARGETS.index(target), math.log(area_decimal), len(history),
           math.log(anchor / base), math.log(mean / anchor) if mean > 0 else 0.0]
    return row, anchor


@lru_cache
def _models():
    info = MODEL_DIR / "cost_model.json"
    if not info.exists():
        return None
    import lightgbm as lgb

    return {name: lgb.Booster(model_file=str(MODEL_DIR / f"cost_{name}.txt")) for name in QUANTILES}


def predict(season: str, target: str, area_decimal: float, history: list[float]) -> dict[str, float] | None:
    """{'low','expected','high'} in taka per decimal, or None when the model files are not there."""
    models = _models()
    if not models:
        return None
    row, anchor = features(season, target, area_decimal, history)
    values = sorted(anchor * math.exp(float(models[name].predict([row])[0])) for name in QUANTILES)
    return dict(zip(QUANTILES, values))  # sorted: separately trained quantiles can cross


FACTORS = ("season", "target", "area", "history_count", "spending_level", "own_trend")  # the order of features()


def explain(season: str, target: str, area_decimal: float, history: list[float]) -> dict | None:
    """Why the middle estimate is what it is: SHAP values (LightGBM's own TreeSHAP) of the middle model.

    Starting from `start` (last season's cost per decimal, or the assumed typical one), multiplying by every effect
    gives that model's estimate. `usual` is what the model adds before looking at this farm.
    """
    models = _models()
    if not models:
        return None
    row, anchor = features(season, target, area_decimal, history)
    *shares, base = models["expected"].predict([row], pred_contrib=True)[0]
    effects = [{"factor": name, "pct": round(math.expm1(float(v)) * 100, 2)}
               for name, v in (("usual", base), *zip(FACTORS, shares)) if name != "target"]
    target_share = math.expm1(float(shares[FACTORS.index("target")]))  # part of "usual" for this one category
    effects[0]["pct"] = round(((1 + effects[0]["pct"] / 100) * (1 + target_share) - 1) * 100, 2)
    return {"start": anchor, "effects": effects}
