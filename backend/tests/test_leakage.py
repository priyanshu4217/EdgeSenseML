"""Columns that give the answer away cannot reach the model, whichever way they are offered."""
import io

import numpy as np
import pytest
from sklearn.base import clone

from api.model import Model
from ml.candidates import candidates, risk_scores
from ml.dataset import CSV, split
from ml.features import DERIVED, FAILURE_MODES, FEATURES, IDENTIFIERS, LABEL, Measurements
from tests.conftest import NORMAL

FORBIDDEN = [LABEL, *FAILURE_MODES, *IDENTIFIERS, "Type"]
# One of each kind of model, with and without the derived quantities.
ONE_OF_EACH = {(family, settings["derived"]): model for family, settings, model in candidates()}


def test_the_features_are_the_five_measurements():
    assert FEATURES == ["air_temperature_k", "process_temperature_k", "rotational_speed_rpm", "torque_nm", "tool_wear_min"]
    assert not set(FEATURES + DERIVED) & set(FORBIDDEN)


def test_training_and_test_data_contain_nothing_else(raw):
    for part in split(raw):
        assert list(part.X.columns) == FEATURES


@pytest.mark.parametrize("key", ONE_OF_EACH, ids=lambda key: f"{key[0]}{', derived' if key[1] else ''}")
def test_a_model_trained_next_to_the_answers_does_not_use_them(train, key):
    X, y = train.X.iloc[:1500], train.y.iloc[:1500]
    with_answers = X.assign(**{LABEL: y}, **train.modes.iloc[:1500])[[LABEL, *FAILURE_MODES, *FEATURES]]

    clean = clone(ONE_OF_EACH[key]).fit(X, y)
    tempted = clone(ONE_OF_EACH[key]).fit(with_answers, y)

    np.testing.assert_array_equal(risk_scores(clean, X), risk_scores(tempted, with_answers))


def test_derived_quantities_are_made_from_the_measurements_only(train):
    X = train.X.iloc[:5]
    np.testing.assert_array_equal(
        Measurements(derived=True).fit_transform(X), Measurements(derived=True).fit_transform(X.assign(HDF=1, UDI=7)))


def test_the_saved_model_only_knows_the_measurements(train):
    model = Model()
    assert model.card["features"] == FEATURES
    X = train.X.iloc[:200]
    np.testing.assert_array_equal(
        risk_scores(model._pipeline, X), risk_scores(model._pipeline, X.assign(**{name: 1 for name in FAILURE_MODES})))


@pytest.mark.parametrize("name", [LABEL, *FAILURE_MODES])
def test_the_api_refuses_them(client, name):
    response = client.post("/api/predictions", json={**NORMAL, name: 1})
    assert response.status_code == 400
    assert name in response.json["fields"]


def test_an_uploaded_copy_of_the_dataset_is_scored_without_them(client):
    lines = CSV.read_text(encoding="utf-8-sig").splitlines()
    # Row 78 is a tool wear failure, and here every row claims to be one.
    original = "\n".join(lines[:100]).encode()
    all_failed = "\n".join([lines[0]] + [line.rsplit(",", 6)[0] + ",1,1,1,1,1,1" for line in lines[1:100]]).encode()

    first, second = (client.post("/api/predictions/file", data={"file": (io.BytesIO(content), "x.csv")}).json
                     for content in (original, all_failed))

    assert first["ignored_columns"] == ["UDI", "Product ID", "Type", LABEL, *FAILURE_MODES]
    assert len(first["results"]) == 99
    assert [row["score"] for row in first["results"]] == [row["score"] for row in second["results"]]
