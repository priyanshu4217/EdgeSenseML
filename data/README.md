# The dataset

`ai4i2020.csv` is the **AI4I 2020 Predictive Maintenance Dataset**, unchanged:

> AI4I 2020 Predictive Maintenance Dataset [Dataset]. (2020). UCI Machine Learning Repository.
> <https://doi.org/10.24432/C5HS5C>

Introduced in S. Matzka, "Explainable Artificial Intelligence for Predictive Maintenance Applications", 2020 Third
International Conference on Artificial Intelligence for Industries (AI4I). Licence: [CC BY
4.0](https://creativecommons.org/licenses/by/4.0/). Downloaded from UCI on 2026-12-25. The training refuses a file with
another checksum.

**It is synthetic.** A program invented all 10,000 rows. Nobody measured a machine.

## Columns

| Column | Use here |
|---|---|
| Air temperature [K], Process temperature [K], Rotational speed [rpm], Torque [Nm], Tool wear [min] | The five inputs |
| Machine failure | The label. 339 of 10,000 rows (3.4%) |
| TWF, HDF, PWF, OSF, RNF | **Never used as input.** They name the kind of failure, so they are known only afterwards and reveal the label. Used to read results |
| UDI, Product ID | **Never used as input.** Row number and serial number |
| Type (L, M, H) | Product quality. Not an input, because the app takes the five measurements only. What that costs is measured in [checks.json](../docs/results/checks.json) |

## What the documentation says, and what the file contains

There are no missing values and no duplicate rows. Checking the rest turned up differences:

| | Documentation | File |
|---|---|---|
| Tool wear failures (TWF) | 51 | 46 |
| Random failures (RNF) | 5 | 19, of which 18 are **not** labelled as a machine failure |
| Failures without any kind | not mentioned | 9 |
| Product types L / M / H | 50 / 30 / 20% | 60 / 30 / 10% |

Three kinds of failure follow exactly from the documented rules, without a single exception:

- Heat (HDF, 115 rows): process minus air temperature below 8.6 K, and speed below 1380 rpm
- Power (PWF, 95): torque times speed below 3500 W or above 9000 W
- Overstrain (OSF, 98): tool wear times torque above 11,000 (L), 12,000 (M) or 13,000 min·Nm (H)

Tool wear failures happen at a random moment once a tool is worn out (198 minutes or more in this file). Random
failures have no cause in the data. No model can predict these two well.

The rows are in the order of the simulated process: tool wear grows by 2, 3 or 5 minutes from row to row, and the
temperatures wander slowly. There is no time stamp and no machine number.
