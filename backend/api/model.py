"""Loads the trained model and turns measurements into a risk."""
import hashlib
import json
import pickle

import numpy as np
import pandas as pd
import sklearn

from ml.candidates import risk_scores
from ml.dataset import ROOT
from ml.features import FEATURES


class Model:
    def __init__(self, folder=ROOT / "models"):
        self.card = json.loads((folder / "model.json").read_text(encoding="utf-8"))
        content = (folder / "model.pkl").read_bytes()
        # Unpickling runs code, so only the file that belongs to this card is opened. This finds mix-ups. It does not
        # protect against someone who can change both files.
        if hashlib.sha256(content).hexdigest() != self.card["sha256"]:
            raise RuntimeError("model.pkl does not belong to model.json. Run the training again.")
        trained_with = self.card["libraries"]["scikit-learn"]
        if trained_with != sklearn.__version__:
            raise RuntimeError(f"The model was trained with scikit-learn {trained_with}, this is {sklearn.__version__}.")
        self.version = self.card["version"]
        self._pipeline = pickle.loads(content)

    def assess(self, readings):
        """Takes a list of {measurement: number} and returns the score, the risk and what is unlike the training data."""
        scores = risk_scores(self._pipeline, pd.DataFrame(readings, columns=FEATURES))
        limits, ranges = self.card["thresholds"], self.card["training"]["ranges"]
        risks = np.select([scores >= limits["high"], scores >= limits["elevated"]], ["high", "elevated"], "low")
        return [
            {
                **{name: reading[name] for name in FEATURES},
                "score": float(score),
                "risk": str(risk),
                "outside_range": [name for name in FEATURES if not ranges[name][0] <= reading[name] <= ranges[name][1]],
            }
            for reading, score, risk in zip(readings, scores, risks)
        ]
