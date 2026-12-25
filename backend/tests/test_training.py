import json
import pickle

import numpy as np
import pytest

from api.model import Model
from ml import evaluate, plots, train as training
from ml.candidates import candidates, risk_scores
from ml.dataset import Records, split
from ml.evaluate import pick_thresholds, report, wilson

SMALL = [option for option in candidates()
         if option[0] == "Alarm limits" or option[1] == {"derived": True, "trees": 50, "depth": 2}]


class Untouchable:
    def __getattr__(self, name):
        raise AssertionError(f"The test data was used: {name}")


@pytest.fixture
def small_training(monkeypatch, tmp_path, train):
    """The real training program with two candidates and 1,500 records, writing to a temporary folder."""
    part = Records(train.X.iloc[:1500], train.y.iloc[:1500], train.modes.iloc[:1500])
    monkeypatch.setattr(training, "candidates", lambda: SMALL)
    monkeypatch.setattr(training, "ROOT", tmp_path)
    monkeypatch.setattr(evaluate, "JOBS", 1)  # worker processes are not worth starting for this
    monkeypatch.setattr(plots, "FOLDER", tmp_path / "plots")

    def run(test, **options):
        monkeypatch.setattr(training, "split", lambda raw: (part, test))
        training.main(**options)
        return json.loads((tmp_path / "models/model.json").read_text()), (tmp_path / "models/model.pkl").read_bytes()

    return run


def test_nothing_is_decided_with_the_test_data(small_training, raw):
    # Without the last step, any use of the test data raises an error.
    without_test, model = small_training(Untouchable(), skip_test=True)
    assert without_test.pop("test") is None

    # With it, everything but the test results stays the same, even if every test label is wrong.
    test = split(raw)[1]
    with_test, same_model = small_training(Records(test.X, 1 - test.y, test.modes))
    assert with_test.pop("test")["records"] == 2000
    assert with_test == without_test
    assert same_model == model


def test_the_reported_test_results_belong_to_the_saved_model(raw):
    model, test = Model(), split(raw)[1]
    scores = risk_scores(model._pipeline, test.X)
    for level in ("high", "elevated"):
        assert report(test.y, scores, model.card["thresholds"][level]) == model.card["test"][f"at_{level}"]


def test_the_split_is_stratified_and_does_not_overlap(raw):
    train, test = split(raw)
    assert not set(train.X.index) & set(test.X.index)
    assert (len(train.y), len(test.y)) == (8000, 2000)
    assert train.y.mean() == pytest.approx(test.y.mean(), abs=0.001)


def test_the_smallest_model_near_the_best_is_chosen():
    def row(ap, size, error=0.02):
        return {"average_precision": ap, "standard_error": error, "size_kb": size}

    best, close_and_small, tiny_but_worse = row(0.90, 4000), row(0.885, 100), row(0.87, 1)
    assert training.choose([best, close_and_small, tiny_but_worse]) is close_and_small


def test_thresholds():
    y = np.array([0] * 90 + [1] * 10)
    scores = np.concatenate([np.linspace(0, 0.5, 90), [0.1], np.linspace(0.6, 0.9, 9)])
    limits = pick_thresholds(y, scores)
    assert limits["high"] == pytest.approx(0.6)       # nine of ten failures, no false alarm
    assert limits["elevated"] == pytest.approx(0.1)   # 95% of ten failures means all ten
    assert limits["elevated"] <= limits["high"]


def test_report_counts_and_intervals():
    result = report(np.array([1, 1, 1, 0, 0, 0]), np.array([0.9, 0.8, 0.1, 0.7, 0.2, 0.1]), 0.5)
    assert [result[name] for name in ("true_positives", "false_positives", "false_negatives", "true_negatives")] == [2, 1, 1, 2]
    assert result["precision"] == result["recall"] == result["f1"] == 0.667
    assert wilson(53, 68) == [0.667, 0.862]
    assert report(np.array([1, 0]), np.array([0.1, 0.1]), 0.5)["precision"] == 0.0


def test_a_model_that_does_not_match_its_card_is_not_loaded(tmp_path):
    source = Model()
    (tmp_path / "model.pkl").write_bytes(pickle.dumps("something else"))
    (tmp_path / "model.json").write_text(json.dumps(source.card))
    with pytest.raises(RuntimeError, match="does not belong"):
        Model(tmp_path)


def test_a_model_from_another_scikit_learn_is_not_loaded(tmp_path):
    from ml.dataset import ROOT
    card = Model().card
    card["libraries"]["scikit-learn"] = "1.0.0"
    (tmp_path / "model.pkl").write_bytes((ROOT / "models/model.pkl").read_bytes())
    (tmp_path / "model.json").write_text(json.dumps(card))
    with pytest.raises(RuntimeError, match="scikit-learn 1.0.0"):
        Model(tmp_path)
