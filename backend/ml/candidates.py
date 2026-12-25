"""The models that are compared, from a simple alarm limit to a random forest."""
from itertools import product

import numpy as np
from sklearn.base import BaseEstimator, OutlierMixin
from sklearn.ensemble import GradientBoostingClassifier, IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.features import Measurements

SEED = 42


class AlarmLimits(OutlierMixin, BaseEstimator):
    """The baseline: how many standard deviations is the most unusual measurement away from its average?

    This is a control chart, the way machines are often watched without machine learning. It needs no labels.
    """

    def fit(self, X, y=None):
        self.mean_ = X.mean(axis=0)
        self.std_ = X.std(axis=0)
        return self

    def score_samples(self, X):
        """Lower is more unusual, as in Isolation Forest."""
        return -np.abs((X - self.mean_) / self.std_).max(axis=1)


def risk_scores(model, X):
    """One number per record, higher is riskier. Only the classifiers' scores can be read as probabilities."""
    if hasattr(model, "predict_proba"):
        return model.predict_proba(X)[:, 1]
    return -model.score_samples(X)


def pipeline(derived, *steps):
    return Pipeline([("measurements", Measurements(derived=derived)), *steps])


def candidates():
    """Yields (family, settings, unfitted pipeline)."""
    yield "Alarm limits", {"derived": False}, pipeline(False, ("model", AlarmLimits()))

    for derived in (False, True):
        yield "Isolation forest", {"derived": derived}, pipeline(
            derived, ("model", IsolationForest(n_estimators=200, random_state=SEED)))

    for derived, alpha in product((False, True), (0.1, 1, 10)):
        yield "Logistic regression", {"derived": derived, "alpha": alpha}, pipeline(
            derived, ("scale", StandardScaler()), ("model", LogisticRegression(alpha=alpha, max_iter=1000)))

    for derived, trees, max_features in product((False, True), (50, 300), ("sqrt", None)):
        yield "Random forest", {"derived": derived, "trees": trees, "max_features": max_features or "all"}, pipeline(
            derived, ("model", RandomForestClassifier(
                n_estimators=trees, max_features=max_features, min_samples_leaf=2, random_state=SEED)))

    for derived, trees, depth in product((False, True), (50, 100, 200), (2, 3)):
        yield "Gradient boosting", {"derived": derived, "trees": trees, "depth": depth}, pipeline(
            derived, ("model", GradientBoostingClassifier(
                n_estimators=trees, max_depth=depth, learning_rate=0.05, subsample=0.8, random_state=SEED)))
