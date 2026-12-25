# EdgeSense ML

[![CI](https://github.com/priyanshu4217/EdgeSenseML/actions/workflows/ci.yml/badge.svg)](https://github.com/priyanshu4217/EdgeSenseML/actions/workflows/ci.yml)

Takes measurements of a milling machine (temperatures, speed, torque, tool wear), estimates how risky they look, and
shows the result on a live dashboard. Built to be honest about its data: which columns give the answer away, what the
test proves, and what every single wrong prediction has in common.

**This is a demonstration on synthetic data.** A program invented the dataset, and fixed rules created most of its
failures. Nothing here shows that the model works on real equipment.

![Four simulated machines. mill-2, mill-3 and mill-4 went through a fault, visible as yellow and red bars. Below, the five measurements of one machine](docs/dashboard.jpg)

| Part | Technology |
|---|---|
| Data and models | Python 3.14, pandas, NumPy, scikit-learn 1.10 |
| API | Flask, gunicorn |
| Dashboard | React 19, Vite, nginx |
| Database | PostgreSQL 17 |
| Device simulation | A Python script without dependencies |
| Runs on | Docker |
| Tests | pytest against a real PostgreSQL, Vitest |

## Run it

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) and about 3 GB of disk space.

```sh
docker compose up -d --build --wait
```

Open <http://localhost:8092>. Then start the simulated machines and watch them on the first page:

```sh
docker compose run --rm simulator
```

One machine stays healthy. The others work normally for 25 seconds, have a fault for 15, and start over. *Check a
reading* takes single values or a CSV file ([example](dashboard/public/example.csv)).

| Command | What it does |
|---|---|
| `docker compose run --rm --build train` | Repeats the whole training, about 4 minutes. Afterwards `git diff` is empty |
| `docker compose run --rm --build benchmark` | Measures size, speed and memory of every model, about 5 minutes |
| `docker compose run --rm --build test` | 51 tests of training and API |
| `cd dashboard; npm ci; npm test` | 14 tests of the dashboard. Needs Node.js 22 or newer |
| `docker compose down -v` | Removes everything, including the stored predictions |

The API can be used directly, too:

```sh
curl -H "Content-Type: application/json" http://localhost:8092/api/predictions -d '{"device": "mill-9",
  "air_temperature_k": 302.4, "process_temperature_k": 310.2, "rotational_speed_rpm": 1318, "torque_nm": 54.6, "tool_wear_min": 60}'
```

## How it works

```mermaid
flowchart TB
  subgraph training [Training, on request]
    CSV[(AI4I 2020 dataset)] --> Split[Random split]
    Split -->|8,000 records| Compare[Compare models, choose, set thresholds]
    Compare --> File[model.pkl and model.json]
    File --> Test[Final test]
    Split -->|2,000 records, once| Test
  end
  subgraph app [Application]
    Sim[Simulated machines] --> Web[nginx and React dashboard]
    User([Browser]) --> Web
    Web --> API[Flask API]
    API -->|every prediction with its model version| DB[(PostgreSQL)]
  end
  File -->|checksum and library version verified| API
```

| Problem | Approach | Code |
|---|---|---|
| Columns that reveal the label | The first step inside every saved model picks the five measurements by name. The split and the API check it again | [features.py](backend/ml/features.py), [test_leakage.py](backend/tests/test_leakage.py) |
| Peeking at the test data | Everything that is decided gets the training data only. A test replaces the test data by an object that raises an error when touched | [train.py](backend/ml/train.py), [test_training.py](backend/tests/test_training.py) |
| "Which model said that?" | The version is made from a hash of the model file and stored with every prediction | [train.py](backend/ml/train.py), [store.py](backend/api/store.py) |
| Preprocessing that differs between training and use | It is part of the saved pipeline | [candidates.py](backend/ml/candidates.py) |
| Values the model never saw | Implausible ones are refused with a reason, such as Celsius instead of kelvin. Plausible but unusual ones are marked | [readings.py](backend/api/readings.py), [model.py](backend/api/model.py) |
| A machine that stops sending | It is shown as silent, not with its last good result | [Machines.jsx](dashboard/src/Machines.jsx) |

[docs/walkthrough.md](docs/walkthrough.md) goes through the code in reading order and explains why each piece is there.

## The data

[AI4I 2020 Predictive Maintenance](https://doi.org/10.24432/C5HS5C) from the UCI repository: 10,000 records, 339
failures (3.4%), no missing values. [data/README.md](data/README.md) has the credits, the licence, and four places where
the file differs from its own documentation.

- **Five columns give the answer away.** They name the kind of failure, so they are known only afterwards. With them,
  the average precision rises from 0.88 to 0.98, and the model would be useless.
- **Most labels follow a formula.** The documented rules alone find 85% of the failures in the training data without one
  false alarm. That is F1 0.92, better than any model here. High scores mean that a model rediscovered these rules.
- **The rows are in the order of the simulated process, and there is only one hot period.** All 115 heat failures lie in
  it. A split by time would put nearly all of them on one side, and there is no machine number to split by.

![Air temperature and temperature difference over the row number. All heat failures lie between rows 3,000 and 5,000](docs/plots/row-order.png)

So the split is **random**, with the same share of failures on both sides: 8,000 records for training, 2,000 for the
final test. That says how well the model does on more records of the same simulation. It says nothing about future
machines.

## Results

All numbers come from the container with fixed library versions. Raw output: [docs/results](docs/results).

### Comparing models, on training data

Three rounds of 5-fold cross-validation. The first number, average precision, is 1 for a perfect ranking and 0.03 for
guessing. Precision, recall and F1 are at the threshold for "high risk".

| | Average precision | Precision | Recall | F1 | Size |
|---|---|---|---|---|---|
| Alarm limits: how unusual is the most unusual value? | 0.21 | 0.23 | 0.28 | 0.25 | 0.5 KB |
| Isolation forest | 0.32 | 0.32 | 0.39 | 0.35 | 3,357 KB |
| Logistic regression | 0.49 | 0.51 | 0.48 | 0.49 | 1.3 KB |
| Random forest, 300 trees | **0.89** | 0.90 | 0.82 | 0.86 | 3,958 KB |
| **Gradient boosting, 100 small trees (chosen)** | 0.88 | 0.93 | 0.81 | 0.86 | 112 KB |

29 combinations of settings were compared. The rows show the best one for each kind of model, and for gradient boosting
the chosen one. The rule for choosing: of all models within one standard
error of the best, take the **smallest**. The forest's lead of 0.012 is below its standard error of 0.015, and it is 35
times as large.

Isolation forest does not belong in the same contest. It learns without labels what is *usual* and scores how much a
record stands out. An unusual record need not be a failure, and here most failures are not unusual enough. Its threshold
was also set with labels, which one would not have in the situation it is made for.

![Precision and recall of the five models](docs/plots/precision-recall.png)

There are two thresholds, both set on held-out training records. **High risk** starts at the score with the best F1
(0.497). **Elevated risk** starts at the highest score that still catches 95% of the failures (0.024).

### The final test

2,000 records with 68 failures, used after everything was decided. The first commit of this repository contains the
decisions without a test result, the second one adds it.

| High risk | Failure | No failure |
|---|---|---|
| **Alarm** | 53 found | 3 false alarms |
| **No alarm** | 15 missed | 1,929 right |

| | Precision (95% interval) | Recall (95% interval) | F1 | Accuracy |
|---|---|---|---|---|
| High risk | **0.95** (0.85 to 0.98) | **0.78** (0.67 to 0.86) | 0.85 | 0.991 |
| Elevated or high risk | 0.22 (0.18 to 0.27) | 0.94 (0.86 to 0.98) | 0.36 | 0.886 |
| Alarm limits (baseline) | 0.21 (0.13 to 0.32) | 0.22 (0.14 to 0.33) | 0.22 | 0.946 |
| Always answering "normal" | none | 0 | 0 | 0.966 |

The last row is why accuracy alone would mislead: doing nothing is right in 96.6% of the cases.

**The elevated level did worse than expected.** On training data its precision was 0.37, in the test 0.22. The scores
come in clumps, and in the final model a clump of about 400 training records lies just above the threshold. It puts 13%
of the training records above it, while 13 of the 15 models that were used to set it put 7 to 9% there. The threshold was
left as it is, because adjusting it now would mean tuning on the test data. The high level is not affected.

### Every wrong prediction

All 18 errors at the high level have an explanation:

| Errors | Why | Example |
|---|---|---|
| 8 missed | The tool was worn out and broke at a **random** moment | Record 2672: wear 221 min, everything else ordinary, score 0.04 |
| 2 missed | The dataset names **no cause** | Record 8507: wear 163 min, ordinary values, score 0.006 |
| 3 missed | The label depends on a **rounding error**. Heat failures need a difference "below 8.6 K". These have exactly 8.6, but the computer gets 310.9 − 302.3 = 8.599999999999966 | Record 3807: score 0.24 |
| 2 missed, 3 false alarms | The limit for strain depends on the **product type**, which is not an input | Record 243 (type L, limit 11,000): strain 11,878, a failure. Record 5989 (type H, limit 13,000): strain 11,873, none |

Of the 27 slow records with a difference of exactly 8.6 K, the rounding error made 12 failures and left 15 alone.

### What the random split hides

Measured on training data by leaving out rows on purpose ([checks.py](backend/ml/checks.py)). The number is the share of
heat failures found:

| | Random folds | Trained without the hot period | Trained with only five heat failures |
|---|---|---|---|
| Gradient boosting (chosen) | 93% | **8%** | 21% (14 to 21%) |
| Random forest | 95% | **9%** | 99% (99 to 100%) |

A failure that is not in the training data is not found, by either model. With a few examples the forest does far
better. **That is an argument against the model chosen here**, and a rule that includes this check would have
preferred the forest. It was not part of the rule, and the test data is used up, so the choice stands.

Adding the product type as a sixth input would raise the average precision from 0.88 to 0.91. The app takes five
measurements, so it is left out.

### Size, speed and memory

One processor core of a laptop (AMD Ryzen 7 5800H) in a container, five new processes per model, 500 readings each,
medians. This compares the models. It says nothing about a particular device, and no such device was used.

| | Average precision | File | One reading | Of that, the model | Memory for the model |
|---|---|---|---|---|---|
| Alarm limits | 0.21 | 0.5 KB | 0.46 ms | 0.005 ms | too small to measure |
| Isolation forest | 0.32 | 3,357 KB | 15.3 ms | 14.5 ms | 5.5 MB |
| Logistic regression | 0.49 | 1.3 KB | 0.89 ms | 0.12 ms | too small to measure |
| Random forest | 0.89 | 3,958 KB | 21.4 ms | 19.8 ms | 7.4 MB |
| **Gradient boosting** | 0.88 | 112 KB | 0.87 ms | 0.28 ms | 0.2 MB |

- **The libraries weigh a thousand times more than the model.** The process needs 197 MB before any model is loaded;
  Python alone needs 9 MB. On a small device the first step would be to get rid of pandas and scikit-learn, not to
  shrink the model.
- The chosen model consists of 300 comparisons and 400 numbers. As plain C arrays that would be about 3 KB. This is a
  calculation, not something that was built.
- The memory of the two forests was the same within 0.2 MB in all five runs. For the small models, the steps in which
  Linux hands out memory are larger than the model itself.

## Known limits

- **Synthetic data, random split.** See above. Real use would need data from real machines, split by machine and by
  time.
- The derived inputs (temperature difference, power, wear times torque) are ordinary physics, but they are also the
  quantities in which the dataset's rules are written. Real failures would not be so kind.
- Every reading is judged by itself. Near a limit the risk jumps back and forth, which the simulator shows well. A real
  monitor would wait for several bad readings in a row, or look at trends.
- The simulator follows the same rules as the dataset. That it gets caught shows that the software works, not that the
  model is good.
- A score is not a guaranteed probability.
- Only single measurements are compared with the training data, not unusual combinations of usual values.
- Training on Windows without Docker gives slightly different numbers for some models, in the third decimal. The chosen
  settings and thresholds were the same.
- Readings that cannot be delivered are lost. There is no sign-in; the app only listens on this computer.

## Tests

51 for training and API, 14 for the dashboard. To check that they can fail, seven safeguards were removed one at a time:
picking the measurements by name, keeping the failure columns out of the training data and out of the feature list,
refusing unknown fields, setting thresholds without the test data, verifying the model file, and marking unusual values.
Tests failed each time.

[GitHub Actions](.github/workflows/ci.yml) runs the tests on every push to `main`. It also starts the whole app from
nothing, lets the simulator send readings and uploads a file. It does not repeat the training.

Everything was also run from a fresh copy of this repository, without stored data or images. Building took 1 minute with
the base images already downloaded, starting 13 seconds.

## Working on it

`docker compose up -d --build` rebuilds whatever changed. For live reload of the dashboard, leave everything running and
use `npm run dev` in `dashboard/`. While changing models, `python -m ml.train --skip-test` leaves the test data alone.
