"""Checks what people and devices send before the model sees it."""
import csv
import io
import math

from ml.features import FEATURES, MEASUREMENTS

# What is physically plausible, with a wide margin. A value outside is a typing error or a wrong unit.
PLAUSIBLE = {
    "air_temperature_k": (250, 350, "K"),
    "process_temperature_k": (250, 400, "K"),
    "rotational_speed_rpm": (0, 10_000, "rpm"),
    "torque_nm": (0, 500, "Nm"),
    "tool_wear_min": (0, 1_000, "min"),
}
MAX_ROWS = 10_000


class Invalid(Exception):
    """Something is wrong with the input. `fields` says what, for each field."""

    def __init__(self, message, fields=None):
        super().__init__(message)
        self.fields = fields or {}


def problem_with(name, value):
    low, high, unit = PLAUSIBLE[name]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return "Enter a number."
    if low <= value <= high:
        return None
    if unit == "K" and -50 <= value <= 125:
        return f"Enter kelvin, not degrees Celsius: {value:g} °C is {value + 273.15:.1f} K."
    return f"Has to be between {low:,} and {high:,} {unit}."


def check(values):
    """Returns the five measurements as numbers, or raises Invalid."""
    problems = {name: "Is missing." if values.get(name) is None else problem_with(name, values[name]) for name in FEATURES}
    problems = {name: problem for name, problem in problems.items() if problem}
    if problems:
        raise Invalid("Some measurements are missing or not plausible.", problems)
    return {name: float(values[name]) for name in FEATURES}


def from_json(body):
    """One reading. Unknown fields are refused, so that a misspelt name is noticed."""
    if not isinstance(body, dict):
        raise Invalid("Send one JSON object with the five measurements.")
    unknown = sorted(set(body) - {*FEATURES, "device"})
    if unknown:
        raise Invalid("There are fields this model does not use.", {name: "Is not a measurement." for name in unknown})
    device = body.get("device")
    if device is not None and not (isinstance(device, str) and 0 < len(device.strip()) <= 50):
        raise Invalid("The device name is not usable.", {"device": "Use 1 to 50 characters."})
    return check(body), device and device.strip()


def from_csv(content):
    """Many readings. Returns (readings with their line numbers, problems, columns that were ignored)."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Invalid("This is not a CSV file in UTF-8.") from None
    # Both this project's names and the headers of the original dataset are understood.
    names = {**{name: name for name in FEATURES}, **{original.lower(): name for name, original in MEASUREMENTS.items()}}
    lines = csv.reader(io.StringIO(text, newline=""))
    try:
        header = [column.strip() for column in next(lines, [])]
        columns = [names.get(column.lower()) for column in header]
        missing = [MEASUREMENTS[name] for name in FEATURES if name not in columns]
        if missing:
            raise Invalid(f"The first line has to name the columns. Missing: {', '.join(missing)}.")
        if len([name for name in columns if name]) != len(FEATURES):
            raise Invalid("A measurement appears in more than one column.")

        readings, problems = [], []
        for cells in lines:
            if not any(cell.strip() for cell in cells):
                continue
            if len(readings) + len(problems) == MAX_ROWS:
                raise Invalid(f"The file has more than {MAX_ROWS:,} rows. Split it.")
            values = {name: number(cell) for name, cell in zip(columns, cells) if name}
            try:
                readings.append((lines.line_num, check(values)))
            except Invalid as invalid:
                problems.append({"line": lines.line_num, "fields": invalid.fields})
    except csv.Error as error:
        raise Invalid(f"The file cannot be read as CSV: {error}.") from None
    if not readings and not problems:
        raise Invalid("The file has no rows below the column names.")
    return readings, problems, [column for column, name in zip(header, columns) if not name and column]


def number(cell):
    if not cell.strip():
        return None
    try:
        return float(cell)
    except ValueError:
        return cell
