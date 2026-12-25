"""Cross-validation, thresholds and the numbers that are reported."""
from dataclasses import dataclass

import numpy as np
from joblib import Parallel, cpu_count, delayed
from sklearn.base import clone
from sklearn.metrics import average_precision_score, confusion_matrix, precision_recall_curve

from ml.candidates import risk_scores

JOBS = min(8, cpu_count())
# An "elevated" risk has to include this share of the failures.
ELEVATED_RECALL = 0.95


@dataclass
class Validation:
    average_precision: np.ndarray  # one value per fold
    y: np.ndarray                  # all held-out records of all folds
    scores: np.ndarray             # their scores, from models that had not seen them


def cross_validate(model, X, y, folds):
    def one(fit, held_out):
        fitted = clone(model).fit(X.iloc[fit], y.iloc[fit])
        return y.iloc[held_out].to_numpy(), risk_scores(fitted, X.iloc[held_out])

    parts = Parallel(n_jobs=JOBS)(delayed(one)(fit, held_out) for fit, held_out in folds)
    return Validation(
        average_precision=np.array([average_precision_score(y, s) for y, s in parts]),
        y=np.concatenate([y for y, _ in parts]),
        scores=np.concatenate([s for _, s in parts]),
    )


def pick_thresholds(y, scores):
    """High risk: the score with the best F1. Elevated: the highest score that still catches 95% of the failures."""
    precision, recall, values = precision_recall_curve(y, scores)
    precision, recall = precision[:-1], recall[:-1]
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-12)
    return {
        "elevated": float(values[recall >= ELEVATED_RECALL].max()),
        "high": float(values[f1.argmax()]),
    }


def wilson(successes, total):
    """95% confidence interval for a share. It is wide because failures are rare."""
    if total == 0:
        return None
    z, p = 1.96, successes / total
    centre = p + z * z / (2 * total)
    spread = z * np.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return [round(float((centre + sign * spread) / (1 + z * z / total)), 3) for sign in (-1, 1)]


def report(y, scores, threshold):
    """Precision, recall and the four counts for one threshold."""
    tn, fp, fn, tp = (int(n) for n in confusion_matrix(y, scores >= threshold, labels=[0, 1]).ravel())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "precision": round(precision, 3),
        "precision_95": wilson(tp, tp + fp),
        "recall": round(recall, 3),
        "recall_95": wilson(tp, tp + fn),
        "f1": round(2 * tp / (2 * tp + fp + fn), 3) if tp else 0.0,
        "accuracy": round((tp + tn) / (tp + tn + fp + fn), 3),
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "true_negatives": tn,
    }
