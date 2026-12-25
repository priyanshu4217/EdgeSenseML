# Walkthrough

The code in reading order, from the dataset to the dashboard. Then: [interview
questions](#questions-an-interviewer-may-ask), a [three-minute demo](#three-minute-demo) and [resume
bullets](#resume-bullets).

Python paths are relative to `backend/`.

## 1. What the model may see

`ml/features.py`

Start here, because the rest depends on it. The dataset has 14 columns, and only five are measurements. Five others
(`TWF`, `HDF`, `PWF`, `OSF`, `RNF`) say *how* the machine failed. They are filled in after the failure, so using them
would be cheating: the test score would be excellent, and the model useless.

`Measurements` is the first step of every pipeline. It picks the five columns **by name** and ignores everything else.
A list of allowed columns is safer than a list of forbidden ones, because a new column is excluded automatically.

With `derived=True` it adds three quantities: the temperature difference, the mechanical power and wear times torque.
They are computed from the measurements, so they are available for every prediction.

## 2. Loading and splitting

`ml/dataset.py`

`load` refuses a file with another checksum, so the reported numbers always belong to this data. `split` puts 2,000
records aside. It is random, and stratified: both parts have 3.4% failures. By chance alone a small part could get
noticeably more or fewer.

`Records` keeps three things apart: `X` for the model, `y` for the label, and `modes`, which is only used to read
results.

## 3. The candidates

`ml/candidates.py`

From simple to complex:

1. **Alarm limits**: how many standard deviations is the most unusual measurement away from its average? This is how
   machines are often watched without machine learning. A model has to beat it to be worth the trouble.
2. **Isolation forest**: learns what is usual, without labels.
3. **Logistic regression**: a weighted sum.
4. **Random forest**: many deep trees that vote.
5. **Gradient boosting**: many small trees, each correcting the ones before.

Each one is tried with and without the derived quantities. For the trees they matter a lot: a tree can only ask "is
torque above 60?", and needs many such steps to imitate "is torque *times* speed above 9,000 watts?".

## 4. Comparing and choosing

`ml/train.py`, functions `compare` and `choose`; `ml/evaluate.py`

Cross-validation: split the training data into five parts, train on four, score the fifth, and rotate. Done three times
with different parts. Every score belongs to a record that the model had not seen.

The models are ranked by **average precision**, because it looks at all thresholds at once and ignores the huge number
of easy normal records. `choose` then takes the smallest model within one standard error of the best.

## 5. Two thresholds

`ml/evaluate.py`, function `pick_thresholds`

A model returns a score. Somebody has to decide from which score on it is an alarm. **High** is the threshold with the
best F1, the balance of precision and recall. **Elevated** is the highest threshold that still catches 95% of the
failures. Both are set on the held-out scores from step 4.

The default of 0.5 would have been a coincidence, not a decision. Here the best F1 happens to lie at 0.497.

## 6. The final test

`ml/train.py`, function `final_test`

The only place that touches the 2,000 test records, and nothing is decided there. It writes down the usual numbers, the
kinds of failure that were found, and **every wrong prediction** with its values. Reading those is how the rounding
error at 8.6 K and the role of the product type were found.

The result is two files: `model.pkl`, the whole pipeline, and `model.json`, its description. The version is a hash of the
file. No date is stored, so repeating the training leaves both files unchanged, and `git diff` proves it.

## 7. Doubting the result

`ml/checks.py`

Three experiments on training data. The first one matters most: leave out the only hot period, and the model finds 8% of
the heat failures instead of 93%.

## 8. The API

`api/model.py`, `api/readings.py`, `api/store.py`, `api/app.py`

- `Model` compares the checksum and the scikit-learn version *before* it opens the file. Unpickling runs code, and
  another library version may load a model without an error and still calculate something else.
- `readings.py` refuses what is implausible and says why. 25 as a temperature is refused with "Enter kelvin, not degrees
  Celsius". Unknown fields are refused, so a misspelt name does not go unnoticed. In files they are ignored and listed,
  because real files have extra columns.
- `Store` saves every prediction with its inputs, score and model version. If the database is down, the answer is 503 and
  "Nothing was saved", not a result that is missing later.

## 9. The simulated machines

`simulator/simulate.py`

Four machines, one reading per second each. It needs nothing but Python, like a small program on a real device would.
When the server cannot be reached it says so, drops the reading and carries on.

## 10. The dashboard

`dashboard/src/Machines.jsx`, `Trend.jsx`, `CheckPage.jsx`, `ModelPage.jsx`

The headline says what needs attention. Each bar is a reading; its height *and* its colour show the risk, so it works
without seeing colours. Moving over one chart shows the same moment in all five.

`stateOf` is the important detail: a machine without a reading for a minute is "silent". Its last reading may have been
fine, but that says nothing about now.

The limits are on the *Model and limits* page and in a line on every page, because somebody who sees "Low risk" may
never open the README.

---

## Questions an interviewer may ask

**Why not accuracy?**
Only 3.4% of the records are failures. A program that always says "normal" is right in 96.6% of the cases and finds
nothing. So I report precision (how many alarms are right), recall (how many failures are found) and the four counts
behind them.

**Which columns leak the target, and how do you know?**
The five failure modes. The documentation says that the label is 1 if at least one of them is 1. I also asked for every
column: would I know this at the moment of the prediction? The row number and the serial number fail as well, because
they describe the record and not the machine. I measured the effect: with the leak, average precision rises from 0.88 to
0.98.

**How do you make sure they never get in?**
Three layers: the split only hands out the five measurements, the first step of the saved pipeline picks them by name,
and the API refuses unknown fields. A test trains every kind of model next to the answers and checks that the scores are
identical. I removed each safeguard once, and the tests failed.

**How was the threshold chosen?**
On held-out training records, never on the test data. "High" has the best F1. That treats a missed failure and a false
alarm as roughly equally bad, which is an assumption: I had no real costs. With real ones I would choose the threshold
with the lowest total cost, probably a lower one, because a broken machine usually costs more than an inspection. The
"elevated" level goes in that direction: it finds 94% of the failures, but only 22% of its alarms are right.

**What does your random split not prove?**
That the model works later, or on another machine. Neighbouring rows have almost the same temperature, so test records
have close relatives in the training data. When I left out the hot period, the model found 8% of the heat failures
instead of 93%. It cannot recognise what it has never seen.

**Why not split by time, then?**
The rows have an order, but only one hot period, and all heat failures are in it. Whichever side gets it, the other has
none. With several such periods I would split by time. There is no machine number, so splitting by machine is
impossible.

**Your scores are high. Do you believe them?**
As a statement about this dataset, yes. But most labels follow a formula. On the training data the formula itself reaches
F1 0.92, and my model 0.86 on held-out records. So I rebuilt a formula, not quite completely. Real failures have no
formula.

**Why gradient boosting, when the random forest scored higher?**
0.893 against 0.881, with a standard error of 0.015: that can be chance. The boosting model is 35 times smaller, and one
reading takes 0.9 instead of 21 ms. But there is a real argument against it. When only five heat failures were left in
the training data, the forest found 99% of the others and boosting 21%. I ran that experiment before the test, but it was
not part of my rule for choosing. Next time it would be.

**Something went wrong in your test. What?**
The elevated level. I expected 37% precision and got 22%. The scores come in clumps, and one large clump moved from just
below the threshold to just above it when I trained on all the data. I left it, because changing it after seeing the
test would make the test worthless. The fix for a next version: set that level by the share of readings one is willing to
look at, and check that share after the final training. That needs no test data.

**Why does Isolation Forest do so badly?**
It answers another question. It learns without labels what is usual and reports what stands out. A rare but harmless
speed stands out. A failure from ordinary wear and slightly high torque does not. It is useful when there are no labels.
Here there are, so comparing it by precision and recall is not quite fair to it.

**Which errors does it make?**
18 in the test. Ten missed failures cannot be predicted: eight are tools that break at a random moment, two have no
cause. Three are heat failures at exactly 8.6 K, where the rule says "below 8.6". They only count as failures because
310.9 − 302.3 is 8.599999999999966 for a computer. The last five depend on the product type, which the app does not ask
for. More tuning would hardly have helped.

**What changes on a real device?**
First the software: the process needs 197 MB, and the model only 0.2 MB of that. On a microcontroller I would write the
300 comparisons as C arrays and check that the results are the same, also with 32-bit numbers. Then the data: sensors
drift, fail and disagree. Then the operation: store readings while the network is down and give them ids, so that
sending them twice does no harm; update models safely and be able to go back; watch whether the measurements still look
like the training data. And finally validation on real failures, split by machine and time. I have done none of this on
hardware yet.

**Is that latency what a device would have?**
No. It was measured on one core of a laptop processor. It is good for comparing the models. A phone or an industrial
computer needs its own measurement, and there the ranking may change.

**How can you be sure that the numbers are reproducible?**
Fixed versions of Python and all direct libraries in the container, fixed random seeds, and a checksum for the data. I
repeated the training from a fresh copy, and Git showed no difference, not even in the model file. Outside the container
some results differ in the third decimal, because boosting often meets two equally good splits, and a rounding
difference decides.

**What would you do next?**
Ask for the product type, which is worth 0.03 in average precision. Judge several readings together, because now an
alarm flickers near a limit. And above all, look for real data.

---

## Three-minute demo

Before: `docker compose up -d --build --wait`, open <http://localhost:8092>, have a terminal in the project folder. Run
`docker compose run --rm simulator` once and stop it with Ctrl+C, so that it is built.

| Time | Do | Say |
|---|---|---|
| 0:00 | Show the first page, start `docker compose run --rm simulator` | "Four simulated milling machines send their measurements every second. A model judges each reading. The data is synthetic, and the page says so." |
| 0:20 | Open *Check a reading*, click *Too little cooling*, *Check reading* | "I can enter a single reading. High risk, with the version of the model that said it. In the test, 53 of 56 records in this category were failures." |
| 0:40 | Change the air temperature to 26.8, check again | "Celsius instead of kelvin. It is refused with a reason, before the model sees it." |
| 0:55 | Back to *Machines*, select mill-3 | "One machine stays healthy, the others develop a fault again and again. On mill-3 the torque jumps and the speed drops. Red dots are high-risk readings." |
| 1:20 | Point at a gap in the red bars | "It flickers, because each reading is judged by itself. A real monitor would wait for several in a row." |
| 1:35 | Upload `data/ai4i2020.csv` under *Check a file* | "This is the dataset itself, including the columns that give the answer away. The page lists them as not used. A test makes sure that they never reach the model." |
| 2:00 | Open *Model and limits* | "95% precision and 78% recall on 2,000 records that were used once. Always saying 'normal' would have 96.6% accuracy, so I do not lead with accuracy." |
| 2:25 | Point at *What it cannot do* | "The split is random. When I left out the only hot period, the model found 8% of the heat failures instead of 93%. That is the number I would discuss before using this anywhere." |
| 2:45 | Point at the comparison | "I took the smallest model that is as good as the best within the margin of error: 112 KB instead of 4 MB, and 24 times faster for one reading." |

If the simulator does not start: the file upload shows the same without it.

## Resume bullets

Choose the ones that fit the role. All numbers are from the README. Say "synthetic dataset" when asked, and better
before that.

**AI/ML engineer**
- Built an anomaly detection service (scikit-learn, Flask, PostgreSQL, React) on the synthetic AI4I 2020 dataset;
  gradient boosting reached 95% precision and 78% recall on a held-out test, against 21% and 22% for fixed alarm limits.
- Prevented target leakage with an allow-list inside the saved pipeline, proven by automated tests, and showed with a
  hold-out experiment that a random split hides a drop in recall from 93% to 8% for an unseen kind of failure.
- Made training reproducible to the byte with pinned containers, and traced every wrong test prediction to its cause.

**Software engineer**
- Developed a containerised application with a Flask API, PostgreSQL and a live React dashboard for single readings,
  CSV files of up to 10,000 rows and streaming devices; every prediction is stored with the exact model version.
- Wrote 65 automated tests, including tests against a real PostgreSQL, and verified them by removing safeguards on
  purpose.

**IoT and device-oriented**
- Compared five kinds of model by quality, size, latency and memory on one CPU core, and chose one that is 35 times
  smaller and 24 times faster per reading than the best-scoring model, at a quality difference within the margin of
  error.
- Wrote a dependency-free device simulator with injected faults and a dashboard that tells silent machines from healthy
  ones.

*Do not claim experience with Qualcomm hardware or embedded deployment on the strength of this project. It has neither.*
