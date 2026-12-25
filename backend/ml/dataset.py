"""Loads the dataset and puts the test rows aside."""
import hashlib
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

from ml.features import FAILURE_MODES, FEATURES, LABEL, MEASUREMENTS

ROOT = Path(__file__).resolve().parents[2]
CSV = ROOT / "data" / "ai4i2020.csv"
SHA256 = "dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e"

TEST_SHARE = 0.2
SEED = 42


@dataclass
class Records:
    X: pd.DataFrame      # the five measurements, nothing else
    y: pd.Series         # 1 = machine failure
    modes: pd.DataFrame  # only for reading results, never for training


def load():
    content = CSV.read_bytes()
    if hashlib.sha256(content).hexdigest() != SHA256:
        raise ValueError(f"{CSV} is not the file this project was measured with.")
    return pd.read_csv(CSV, encoding="utf-8-sig", index_col="UDI")


def records(raw):
    renamed = raw.rename(columns={original: name for name, original in MEASUREMENTS.items()})
    return Records(X=renamed[FEATURES], y=raw[LABEL], modes=raw[FAILURE_MODES])


def split(raw):
    """A random split that keeps the share of failures equal. See the README for what it does not prove."""
    train, test = train_test_split(raw, test_size=TEST_SHARE, stratify=raw[LABEL], random_state=SEED)
    return records(train), records(test)
