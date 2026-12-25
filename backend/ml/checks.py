"""Three experiments on the training data that say how far the results can be trusted.

1. Leave out the only hot period, or most of it: what a random split hides.
2. Give the model the columns that reveal the label: why they are excluded.
3. Give the model the product type: what the five measurements leave out.
"""
import json

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.model_selection import RepeatedStratifiedKFold

from ml.candidates import candidates, risk_scores
from ml.dataset import ROOT, load, records, split
from ml.evaluate import cross_validate
from ml.features import FAILURE_MODES, LABEL, Measurements
from ml.train import FOLDS, REPEATS, SEED, write_json

# Row numbers. The rows are in the order of the simulated process, and all heat failures lie in this stretch.
HOT_PERIOD = (3001, 5000)
# Leaving out this stretch instead keeps five heat failures in the training data. With so few, chance matters, so the
# models are trained with several random seeds.
MOST_OF_IT = (4001, 6000)
SEEDS = range(8)


def documented_rules(raw):
    """The rules from the dataset's documentation that created most labels. Not a model: it knows the answer."""
    m = records(raw).X
    difference = m.process_temperature_k - m.air_temperature_k
    power = m.torque_nm * m.rotational_speed_rpm * 2 * np.pi / 60
    strain_limit = raw["Type"].map({"L": 11_000, "M": 12_000, "H": 13_000})
    heat = (difference < 8.6) & (m.rotational_speed_rpm < 1380)
    return heat | (power < 3500) | (power > 9000) | (m.tool_wear_min * m.torque_nm > strain_limit)


def heat_failures_found(model, train, threshold, folds):
    heat = train.modes["HDF"].to_numpy() == 1
    found = total = 0
    for fit, held_out in folds:
        fitted = clone(model).fit(train.X.iloc[fit], train.y.iloc[fit])
        scores = risk_scores(fitted, train.X.iloc[held_out][heat[held_out]])
        found, total = found + int((scores >= threshold).sum()), total + len(scores)
    return round(found / total, 3)


def main():
    raw = load()
    train, _ = split(raw)
    raw_train = raw.loc[train.X.index]
    card = json.loads((ROOT / "models/model.json").read_text(encoding="utf-8"))
    models = {(family, json.dumps(settings)): model for family, settings, model in candidates()}

    row_number = train.X.index.to_numpy()

    def without(first, last):
        held_out = (row_number >= first) & (row_number <= last)
        return [(np.flatnonzero(~held_out), np.flatnonzero(held_out))]

    random_folds = list(RepeatedStratifiedKFold(n_splits=FOLDS, n_repeats=REPEATS, random_state=SEED).split(train.X, train.y))
    fit, _ = without(*MOST_OF_IT)[0]
    hot_period = []
    for row in (row for row in card["validation"] if row["family"] in ("Gradient boosting", "Random forest")):
        model, high = models[row["family"], json.dumps(row["settings"])], row["thresholds"]["high"]
        few = [heat_failures_found(clone(model).set_params(model__random_state=seed), train, high, without(*MOST_OF_IT))
               for seed in SEEDS]
        hot_period.append({
            "family": row["family"], "settings": row["settings"],
            "heat_failures_found": {
                "random folds": heat_failures_found(model, train, high, random_folds),
                "trained without the hot period": heat_failures_found(model, train, high, without(*HOT_PERIOD)),
                "trained with five heat failures": {
                    "median": round(float(np.median(few)), 3), "lowest": min(few), "highest": max(few)},
            },
        })

    chosen = models[card["family"], json.dumps(card["settings"])]
    measurements = pd.DataFrame(Measurements(derived=card["settings"]["derived"]).transform(train.X))

    def with_columns(extra=None):
        X = measurements if extra is None else pd.concat([measurements, extra.reset_index(drop=True)], axis=1)
        X.columns = range(X.shape[1])
        ap = cross_validate(chosen.named_steps["model"], X, train.y, random_folds).average_precision
        return round(float(ap.mean()), 4)

    rules = documented_rules(raw_train)
    result = {
        "hot_period_rows": HOT_PERIOD,
        "heat_failures_left_in_the_third_case": int(train.modes["HDF"].iloc[fit].sum()),
        "heat_failures_in_training_data": int(train.modes["HDF"].sum()),
        "hot_period": hot_period,
        "average_precision": {
            "five measurements": with_columns(),
            "plus product type": with_columns(pd.get_dummies(raw_train["Type"], dtype=float)),
            "plus the failure mode columns (leak)": with_columns(raw_train[FAILURE_MODES]),
        },
        "documented_rules": {
            "precision": round(float(raw_train[LABEL][rules].mean()), 3),
            "recall": round(float(rules[raw_train[LABEL] == 1].mean()), 3),
        },
    }
    write_json(ROOT / "docs" / "results" / "checks.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
