"""Compares the models, chooses one, sets the thresholds and measures the result once on the test data.

    python -m ml.train               everything
    python -m ml.train --skip-test   leaves the test data alone, for use while still changing things
"""
import argparse
import hashlib
import json
import pickle
import platform

import numpy as np
import sklearn
from sklearn.base import clone
from sklearn.model_selection import RepeatedStratifiedKFold

from ml import plots
from ml.candidates import candidates, risk_scores
from ml.dataset import ROOT, SHA256, load, split
from ml.evaluate import cross_validate, pick_thresholds, report
from ml.features import FAILURE_MODES, FEATURES

FOLDS, REPEATS, SEED = 5, 3, 42


def compare(train, options=None):
    """Scores every candidate on the same folds of the training data."""
    folds = list(RepeatedStratifiedKFold(n_splits=FOLDS, n_repeats=REPEATS, random_state=SEED).split(train.X, train.y))
    rows = []
    for family, settings, model in options or candidates():
        validation = cross_validate(model, train.X, train.y, folds)
        thresholds = pick_thresholds(validation.y, validation.scores)
        # A fresh copy, fitted once: fitting the same object again changes the saved bytes, though not the model.
        fitted = clone(model).fit(train.X, train.y)
        ap = validation.average_precision
        rows.append({
            "family": family,
            "settings": settings,
            "average_precision": round(float(ap.mean()), 4),
            # Divided by the folds of one round, not by all 15: the repeats reuse the same records.
            "standard_error": round(float(ap.std(ddof=1) / np.sqrt(FOLDS)), 4),
            "size_kb": round(len(pickle.dumps(fitted)) / 1024, 1),
            "thresholds": thresholds,
            "at_high": shares(validation, thresholds["high"]),
            "at_elevated": shares(validation, thresholds["elevated"]),
            "bands": bands(validation, thresholds),
            "model": fitted,
            "validation": validation,
        })
        print(f"{family:20s} {rows[-1]['average_precision']:.4f}  {rows[-1]['size_kb']:8.1f} KB  {settings}", flush=True)
    return rows


def shares(validation, threshold):
    """No counts or intervals here: every record is in the validation results once per repeat."""
    full = report(validation.y, validation.scores, threshold)
    return {name: full[name] for name in ("precision", "recall", "f1", "accuracy")}


def choose(rows):
    """The smallest model within one standard error of the best one: a difference below that may be chance."""
    best = max(rows, key=lambda row: row["average_precision"])
    limit = best["average_precision"] - best["standard_error"]
    return min((row for row in rows if row["average_precision"] >= limit), key=lambda row: row["size_kb"])


def bands(validation, thresholds):
    """How many records of each risk category were failures. This is what a category means."""
    y, s = validation.y, validation.scores
    inside = {
        "low": s < thresholds["elevated"],
        "elevated": (s >= thresholds["elevated"]) & (s < thresholds["high"]),
        "high": s >= thresholds["high"],
    }
    return {name: {"share_of_records": round(float(mask.mean()), 4),
                   "failure_rate": round(float(y[mask].mean()), 4) if mask.any() else None}
            for name, mask in inside.items()}


def final_test(test, model, thresholds, baseline):
    """The only place where the test data is used. Nothing is decided here."""
    scores = risk_scores(model, test.X)
    high = scores >= thresholds["high"]
    elevated = scores >= thresholds["elevated"]
    wrong = test.X.assign(score=scores.round(4), failure=test.y, modes=test.modes.apply(
        lambda row: "+".join(mode for mode in FAILURE_MODES if row[mode]) or "none", axis=1))
    return {
        "records": len(test.y),
        "failures": int(test.y.sum()),
        "always_normal_accuracy": round(1 - float(test.y.mean()), 3),
        "at_high": report(test.y, scores, thresholds["high"]),
        "at_elevated": report(test.y, scores, thresholds["elevated"]),
        "baseline_at_high": report(test.y, risk_scores(baseline["model"], test.X), baseline["thresholds"]["high"]),
        "found_by_failure_mode": {
            mode: {"failures": int(mask.sum()), "high": int((mask & high).sum()), "elevated": int((mask & elevated).sum())}
            for mode, mask in {
                **{mode: (test.modes[mode] == 1) & (test.y == 1) for mode in FAILURE_MODES},
                "none given": (test.modes.max(axis=1) == 0) & (test.y == 1),
            }.items()
        },
        "missed": wrong[(test.y == 1) & ~high].reset_index().to_dict("records"),
        "false_alarms": wrong[(test.y == 0) & high].reset_index().to_dict("records"),
    }


def develop(train, options=None):
    """Everything that is decided: model, settings and thresholds. Gets the training data only."""
    rows = compare(train, options)
    return rows, choose(rows)


def one_per_family(rows, plain, chosen):
    """The chosen settings for the chosen kind of model, the best settings for every other kind."""
    best = {}
    for row, result in zip(rows, plain):
        family = row["family"]
        if row is chosen:
            best[family] = {**result, "chosen": True}
        elif family != chosen["family"] and (
                family not in best or result["average_precision"] > best[family]["average_precision"]):
            best[family] = {**result, "chosen": False}
    return list(best.values())


def write_json(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def main(skip_test=False):
    train, test = split(load())
    rows, chosen = develop(train)
    content = pickle.dumps(chosen["model"], protocol=5)
    digest = hashlib.sha256(content).hexdigest()
    plain = [{key: value for key, value in row.items() if key not in ("model", "validation")} for row in rows]

    card = {
        # Made from the content, so the same training gives the same version and a different model never shares one.
        "version": f"{chosen['family'].lower().replace(' ', '-')}-{digest[:8]}",
        "sha256": digest,
        "family": chosen["family"],
        "settings": chosen["settings"],
        "features": FEATURES,
        "thresholds": chosen["thresholds"],
        "bands": chosen["bands"],
        "training": {
            "dataset": "AI4I 2020 Predictive Maintenance (synthetic)",
            "dataset_sha256": SHA256,
            "records": len(train.y),
            "failures": int(train.y.sum()),
            "ranges": {name: [float(train.X[name].min()), float(train.X[name].max())] for name in FEATURES},
        },
        "libraries": {"python": platform.python_version(), "scikit-learn": sklearn.__version__, "numpy": np.__version__},
        # One row per kind of model: the chosen settings, or else the best ones.
        "validation": one_per_family(rows, plain, chosen),
        "test": None if skip_test else final_test(test, chosen["model"], chosen["thresholds"], rows[0]),
    }
    (ROOT / "models").mkdir(exist_ok=True)
    (ROOT / "models" / "model.pkl").write_bytes(content)
    write_json(ROOT / "models" / "model.json", card)
    write_json(ROOT / "docs" / "results" / "model-comparison.json", plain)

    plots.precision_recall(rows, chosen)

    print(f"\nChosen: {card['version']} {card['settings']}\nThresholds: {card['thresholds']}")
    print("Validation, high risk:    ", chosen["at_high"])
    print("Validation, elevated risk:", chosen["at_elevated"])
    if card["test"]:
        for name in ("at_high", "at_elevated", "baseline_at_high"):
            print(f"Test, {name}:", card["test"][name])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skip-test", action="store_true")
    main(**vars(parser.parse_args()))
