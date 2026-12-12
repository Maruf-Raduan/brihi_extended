"""Make synthetic farm cost histories and train the LightGBM quantile models the backend reads.

    cd backend && uv run python ../ml/train_cost_model.py

Everything here is invented: see agri.services.cost_model. The scores printed at the end only say how well the model
recovered this script's own rules.
"""
import json

import lightgbm as lgb
import numpy as np

from agri.services import cost_model as cm

FARMS, YEARS, SEED = 4000, 6, 7


def synthetic_farm(rng) -> list[dict]:
    """One farm, one season name, several years: area, and cost per decimal of every category."""
    season = cm.SEASONS[rng.integers(3)]
    area = float(np.clip(rng.lognormal(np.log(50), 0.8), 5, 600))
    habit = rng.lognormal(0, 0.15, len(cm.CATEGORIES))  # this farmer spends more or less than usual
    scale = (area / 50) ** -0.05  # a little cheaper per decimal on bigger land
    price = rng.lognormal(0, 0.08)  # where prices stood when the history starts
    years = []
    for _ in range(YEARS):
        price *= 1 + rng.normal(0.08, 0.04)
        shock = rng.lognormal(0, 0.06)  # a dry or a pest year moves everything
        costs = np.array(cm.TYPICAL[season]) * habit * scale * price * shock * rng.lognormal(0, 0.12, len(cm.CATEGORIES))
        years.append(dict(zip(cm.CATEGORIES, costs.tolist()), total=float(costs.sum())))
    return [{"season": season, "area": area, "years": years}]


def table(farms: list[dict], rng) -> tuple[np.ndarray, np.ndarray]:
    rows, targets = [], []
    for farm in farms:
        for year in range(YEARS):
            known = int(rng.integers(0, year + 1))  # real farmers have patchy history, often none
            for target in cm.TARGETS:
                history = [farm["years"][i][target] for i in range(year - known, year)]
                row, anchor = cm.features(farm["season"], target, farm["area"], history)
                rows.append(row)
                targets.append(np.log(farm["years"][year][target] / anchor))
    return np.array(rows), np.array(targets)


def main():
    rng = np.random.default_rng(SEED)
    farms = [f for _ in range(FARMS) for f in synthetic_farm(rng)]
    cut = int(len(farms) * 0.8)  # test farms are never seen in training
    x, y = table(farms[:cut], rng)
    x_test, y_test = table(farms[cut:], rng)

    cm.MODEL_DIR.mkdir(parents=True, exist_ok=True)
    predicted = {}
    for name, alpha in cm.QUANTILES.items():
        model = lgb.train({"objective": "quantile", "alpha": alpha, "learning_rate": 0.05, "num_leaves": 31,
                           "min_data_in_leaf": 100, "verbosity": -1, "seed": SEED, "deterministic": True},
                          lgb.Dataset(x, y, categorical_feature=[0, 1]), num_boost_round=300)
        model.save_model(str(cm.MODEL_DIR / f"cost_{name}.txt"))
        predicted[name] = model.predict(x_test)

    anchor_error = np.abs(np.expm1(-y_test))  # "same as last time" as the baseline
    report = {
        "data": "synthetic", "train_rows": len(y), "test_rows": len(y_test),
        "median_abs_pct_error": round(float(np.median(np.abs(np.expm1(predicted["expected"] - y_test)))) * 100, 1),
        "baseline_median_abs_pct_error": round(float(np.median(anchor_error)) * 100, 1),
        "inside_low_high": round(float(np.mean((y_test >= predicted["low"]) & (y_test <= predicted["high"]))), 3),
    }
    (cm.MODEL_DIR / "cost_model.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
