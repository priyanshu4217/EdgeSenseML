"""Pictures of the training data and of the comparison. The test rows are never plotted."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import precision_recall_curve

from ml.dataset import ROOT, load, split
from ml.features import DERIVED, FEATURES, Measurements

FOLDER = ROOT / "docs" / "plots"
INK, INK_2, GRID, AXIS, NORMAL = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#c2c2c2"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
LABELS = {
    "air_temperature_k": "Air temperature (K)",
    "process_temperature_k": "Process temperature (K)",
    "rotational_speed_rpm": "Rotational speed (rpm)",
    "torque_nm": "Torque (Nm)",
    "tool_wear_min": "Tool wear (min)",
    "temperature_difference_k": "Process minus air temperature (K)",
    "power_w": "Mechanical power (W)",
    "wear_times_torque": "Tool wear × torque (min·Nm)",
}

plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["DejaVu Sans"], "font.size": 9, "text.color": INK,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK_2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 9.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "xtick.color": INK_2, "ytick.color": INK_2,
    "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "legend.frameon": False, "figure.dpi": 130,
})


def save(figure, name):
    FOLDER.mkdir(parents=True, exist_ok=True)
    # Without the default metadata the file is the same after every run.
    figure.savefig(FOLDER / name, metadata={"Software": None}, bbox_inches="tight", facecolor="white")
    plt.close(figure)


def distributions(train):
    columns = Measurements(derived=True)
    values, failed = columns.fit_transform(train.X), train.y.to_numpy() == 1
    figure, axes = plt.subplots(2, 4, figsize=(12, 5.2), layout="constrained")
    for axis, name, column in zip(axes.flat, FEATURES + DERIVED, values.T):
        bins = np.linspace(*np.percentile(column, [0, 100]), 31)
        axis.hist(column[~failed], bins, density=True, color=NORMAL, label=f"Normal ({(~failed).sum():,})")
        axis.hist(column[failed], bins, density=True, histtype="step", linewidth=2, color=SERIES[0], label=f"Failure ({failed.sum()})")
        axis.set_title(LABELS[name])
        axis.set_yticks([])
        axis.grid(False)
        axis.spines["left"].set_visible(False)
    figure.legend(*axes[0, 0].get_legend_handles_labels(), loc="outside upper left", ncols=2)
    save(figure, "distributions.png")


def row_order(train):
    X, heat = train.X.sort_index(), train.modes["HDF"].sort_index() == 1
    figure, axes = plt.subplots(2, 1, figsize=(10, 4.6), sharex=True, layout="constrained")
    for axis, title, values in (
        (axes[0], "Air temperature (K)", X.air_temperature_k),
        (axes[1], "Process minus air temperature (K)", X.process_temperature_k - X.air_temperature_k),
    ):
        axis.plot(X.index, values, color=AXIS, linewidth=1)
        axis.scatter(X.index[heat], values[heat], s=22, color=SERIES[0], edgecolor="white", linewidth=0.6, zorder=3,
                     label=f"Heat dissipation failure ({heat.sum()})")
        axis.set_title(title)
    axes[0].legend(loc="upper left")
    axes[1].set_xlabel("Row number, which follows the simulated process")
    save(figure, "row-order.png")


def precision_recall(rows, chosen):
    """The best settings of each family, on held-out training records."""
    figure, axis = plt.subplots(figsize=(7.2, 4.8), layout="constrained")
    families = list(dict.fromkeys(row["family"] for row in rows))
    for family, colour in zip(families, SERIES[::-1]):
        best = chosen if family == chosen["family"] else max(
            (row for row in rows if row["family"] == family), key=lambda row: row["average_precision"])
        precision, recall, _ = precision_recall_curve(best["validation"].y, best["validation"].scores)
        axis.plot(recall, precision, color=colour, linewidth=2, label=f"{family} ({best['average_precision']:.2f})")
    for name in ("high", "elevated"):
        point = chosen[f"at_{name}"]
        axis.scatter(point["recall"], point["precision"], s=60, color=SERIES[0], edgecolor="white", linewidth=1.5, zorder=4)
        axis.annotate(f"{name} risk", (point["recall"], point["precision"]), xytext=(-8, -14), textcoords="offset points",
                      ha="right", color=INK)
    axis.set(xlabel="Recall: share of failures found", ylabel="Precision: share of alarms that are right", xlim=(0, 1.01), ylim=(0, 1.02))
    axis.legend(title="Average precision", loc="upper left", bbox_to_anchor=(1, 1), alignment="left", reverse=True)
    save(figure, "precision-recall.png")


def main():
    train, _ = split(load())
    distributions(train)
    row_order(train)


if __name__ == "__main__":
    main()
