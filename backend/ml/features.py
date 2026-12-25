"""What the model may see. Nothing outside MEASUREMENTS can reach it."""
import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin

# Name used in this project -> column in the dataset.
MEASUREMENTS = {
    "air_temperature_k": "Air temperature [K]",
    "process_temperature_k": "Process temperature [K]",
    "rotational_speed_rpm": "Rotational speed [rpm]",
    "torque_nm": "Torque [Nm]",
    "tool_wear_min": "Tool wear [min]",
}
FEATURES = list(MEASUREMENTS)

LABEL = "Machine failure"
# Each of these says which kind of failure happened. They are known only after the failure and give the label away.
FAILURE_MODES = ["TWF", "HDF", "PWF", "OSF", "RNF"]
# Row number and serial number. They describe the record, not the condition of the machine.
IDENTIFIERS = ["UDI", "Product ID"]

DERIVED = ["temperature_difference_k", "power_w", "wear_times_torque"]


class Measurements(TransformerMixin, BaseEstimator):
    """First step of every pipeline: picks the five measurements by name and drops every other column.

    With derived=True it adds three physical quantities. They are known at prediction time, but they are also what the
    dataset's failure rules are written in, which makes this dataset easier than real machines would be.
    """

    def __init__(self, derived=False):
        self.derived = derived

    def fit(self, X, y=None):
        self.n_features_in_ = len(FEATURES)
        return self

    def transform(self, X):
        values = X[FEATURES].to_numpy(dtype=np.float64)
        if not self.derived:
            return values
        air, process, speed, torque, wear = values.T
        power = torque * speed * (2 * np.pi / 60)
        return np.column_stack([values, process - air, power, wear * torque])

    def get_feature_names_out(self, input_features=None):
        return np.array(FEATURES + DERIVED if self.derived else FEATURES, dtype=object)
