"""Measures what each model costs: size, time for one reading, memory. Run it with: docker compose run --rm benchmark

Every model is measured in new processes, so that none finds memory or caches prepared by another one. The container
gets one processor core. That makes the models comparable. It does not imitate a particular device.
"""
import gc
import json
import pickle
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from statistics import median

import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone

from ml.candidates import candidates, risk_scores
from ml.dataset import ROOT, load, split
from ml.features import FEATURES
from ml.train import write_json

RUNS = 5
WARM_UP, READINGS = 100, 500


def memory_mb(field="VmRSS"):
    """Memory of this process as Linux counts it. VmHWM is the highest value so far."""
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith(field):
            return int(line.split()[1]) / 1024
    raise RuntimeError(f"{field} not found")


def timed(action, items):
    """Milliseconds for each call."""
    durations = []
    for item in items:
        started = time.perf_counter_ns()
        action(item)
        durations.append((time.perf_counter_ns() - started) / 1e6)
    return durations[WARM_UP:]


def measure(path):
    """Runs in a process of its own. By now it has loaded the libraries, but no model."""
    train, _ = split(load())
    rows = train.X.sample(WARM_UP + READINGS, random_state=1)
    readings = rows.to_dict("records")
    gc.collect()
    libraries = memory_mb()

    started = time.perf_counter()
    model = pickle.loads(Path(path).read_bytes())
    loading = (time.perf_counter() - started) * 1000
    loaded = memory_mb()

    # The same steps as in the API: a dictionary comes in, a score comes out.
    whole = timed(lambda reading: risk_scores(model, pd.DataFrame([reading], columns=FEATURES)), readings)
    # Only the last step, which would be left if the rest were rewritten.
    prepared, last = model[:-1].transform(rows), model[-1]
    alone = timed(lambda row: risk_scores(last, row), [prepared[i:i + 1] for i in range(len(prepared))])
    started = time.perf_counter()
    risk_scores(model, rows)
    together = (time.perf_counter() - started) * 1000 / len(rows)

    print(json.dumps({
        "load_ms": loading,
        "one_reading_ms": median(whole), "one_reading_p99_ms": float(np.percentile(whole, 99)),
        "model_only_ms": median(alone), "many_readings_ms_each": together,
        "libraries_mb": libraries, "model_mb": loaded - libraries, "peak_mb": memory_mb("VmHWM"),
    }))


def child(path):
    result = subprocess.run([sys.executable, "-m", "ml.benchmark", path], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def main():
    card = json.loads((ROOT / "models/model.json").read_text(encoding="utf-8"))
    unfitted = {(family, json.dumps(settings)): model for family, settings, model in candidates()}
    train, _ = split(load())
    python_alone = float(subprocess.run(
        [sys.executable, "-S", "-c", "print([int(l.split()[1]) / 1024 for l in open('/proc/self/status') if l.startswith('VmRSS')][0])"],
        capture_output=True, text=True, check=True).stdout)

    results = []
    with tempfile.TemporaryDirectory() as folder:
        for row in card["validation"]:
            model = clone(unfitted[row["family"], json.dumps(row["settings"])]).fit(train.X, train.y)
            path = Path(folder) / "model.pkl"
            path.write_bytes(pickle.dumps(model, protocol=5))
            runs = [child(str(path)) for _ in range(RUNS)]
            result = {
                "family": row["family"], "settings": row["settings"], "chosen": row["chosen"],
                "average_precision": row["average_precision"], "size_kb": round(path.stat().st_size / 1024, 1),
                **{name: {"median": round(median(run[name] for run in runs), 4),
                          "lowest": round(min(run[name] for run in runs), 4),
                          "highest": round(max(run[name] for run in runs), 4)} for name in runs[0]},
            }
            if hasattr(model[-1], "estimators_"):
                trees = [tree.tree_ for tree in np.ravel(model[-1].estimators_)]
                result["trees"] = len(trees)
                result["leaves"] = int(sum(tree.n_leaves for tree in trees))
                result["splits"] = int(sum(tree.node_count for tree in trees)) - result["leaves"]
            results.append(result)
            print(f"{row['family']:20s} {result['size_kb']:8.1f} KB  one reading {result['one_reading_ms']['median']:7.3f} ms  "
                  f"model only {result['model_only_ms']['median']:7.3f} ms  model memory {result['model_mb']['median']:6.1f} MB "
                  f"({result['model_mb']['lowest']:.1f} to {result['model_mb']['highest']:.1f})  "
                  f"peak {result['peak_mb']['median']:.0f} MB", flush=True)

    write_json(ROOT / "docs" / "results" / "benchmark.json", {
        "setup": {
            "runs": RUNS, "readings_per_run": READINGS,
            # Allowed processor time and period in microseconds: equal numbers mean one core.
            "cpu_max": Path("/sys/fs/cgroup/cpu.max").read_text().strip(),
            "python": platform.python_version(), "scikit-learn": sklearn.__version__, "machine": platform.machine(),
        },
        "python_alone_mb": round(python_alone, 1),
        "models": results,
    })
    print(f"Python without any library: {python_alone:.0f} MB")


if __name__ == "__main__":
    measure(sys.argv[1]) if len(sys.argv) > 1 else main()
