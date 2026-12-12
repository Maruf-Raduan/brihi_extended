"""Train the price-movement quantile models on the WFP coarse rice series and record how well they backtest.

    cd backend && uv run python ../ml/train_price_model.py
"""
import collections
import csv
import json
import math

import lightgbm as lgb
import numpy as np

from agri.services import market

HORIZONS = (1, 2, 3)
TEST_STARTS = ("2023-07", "2024-07", "2025-07")  # each tests the following twelve months


def index(date: str) -> int:
    return int(date[:4]) * 12 + int(date[5:7]) - 1


def table():
    series = collections.defaultdict(dict)
    with open(market.CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            series[r["market"]][index(r["date"])] = float(r["taka_per_kg"])
    rows = [([now % 12, h], math.log(s[now + h] / p), now)
            for s in series.values() for now, p in s.items() for h in HORIZONS if now + h in s]
    return tuple(np.array(column) for column in zip(*rows))


def train(x, y, alpha):
    return lgb.train({"objective": "quantile", "alpha": alpha, "learning_rate": 0.03, "num_leaves": 15,
                      "min_data_in_leaf": 200, "verbosity": -1, "seed": 7, "deterministic": True},
                     lgb.Dataset(x, y, categorical_feature=[0]), 200)


def main():
    x, y, at = table()
    tests = []
    for start in TEST_STARTS:
        cut = index(start)
        fit, test = at + max(HORIZONS) < cut, (at >= cut) & (at < cut + 12)  # nothing from the test year is fitted
        p = {n: train(x[fit], y[fit], a).predict(x[test]) for n, a in market.QUANTILES.items()}
        tests.append({"from": start, "rows": int(test.sum()),
                      "model_error_pct": round(float(np.mean(np.abs(p["expected"] - y[test]))) * 100, 2),
                      "unchanged_error_pct": round(float(np.mean(np.abs(y[test]))) * 100, 2),
                      "inside_range": round(float(np.mean((y[test] >= p["low"]) & (y[test] <= p["high"]))), 2)})
    for name, alpha in market.QUANTILES.items():
        train(x, y, alpha).save_model(str(market.MODEL.parent / f"price_{name}.txt"))
    report = {"rows": len(y), "backtests": tests,
              "beats_unchanged": all(t["model_error_pct"] < t["unchanged_error_pct"] for t in tests)}
    market.MODEL.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
