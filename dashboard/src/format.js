export const MEASUREMENTS = [
  { name: 'air_temperature_k', label: 'Air temperature', unit: 'K', digits: 1 },
  { name: 'process_temperature_k', label: 'Process temperature', unit: 'K', digits: 1 },
  { name: 'rotational_speed_rpm', label: 'Rotational speed', unit: 'rpm', digits: 0 },
  { name: 'torque_nm', label: 'Torque', unit: 'Nm', digits: 1 },
  { name: 'tool_wear_min', label: 'Tool wear', unit: 'min', digits: 0 },
];

export const RISKS = { low: 'Low risk', elevated: 'Elevated risk', high: 'High risk' };
export const SOURCES = { form: 'Form', file: 'File', device: 'Machine' };

const numbers = [0, 1, 2, 3].map((digits) =>
  new Intl.NumberFormat('en', { minimumFractionDigits: digits, maximumFractionDigits: digits }));

export const number = (value, digits = 0) => numbers[digits].format(value);
export const percent = (share, digits = 0) => `${number(share * 100, digits)}%`;

/** Small scores need three decimals: the border to "elevated" is at 0.024. */
export const score = (value) => number(value, value < 0.1 ? 3 : 2);

export const clock = (at) => new Date(at).toLocaleTimeString('en-GB');
export const dayAndTime = (at) => new Date(at).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'medium' });

/** Celsius for a temperature that is typed in kelvin, or null while it is not a sensible number. */
export function celsius(kelvin) {
  const value = Number(kelvin);
  return String(kelvin).trim() && value >= 200 && value < 1000 ? `${number(value - 273.15, 1)} °C` : null;
}

export const nameOf = (measurement) => MEASUREMENTS.find(({ name }) => name === measurement)?.label ?? measurement;

/** "a", "a and b", "a, b and c" */
export const list = (items) => new Intl.ListFormat('en-GB').format(items);

/** How many test records were in each risk category, and how many of them were failures. */
export function categoriesInTest(test) {
  const { at_high: high, at_elevated: atLeastElevated } = test;
  const flagged = high.true_positives + high.false_positives;
  return {
    high: { records: flagged, failures: high.true_positives },
    elevated: {
      records: atLeastElevated.true_positives + atLeastElevated.false_positives - flagged,
      failures: atLeastElevated.true_positives - high.true_positives,
    },
    low: {
      records: atLeastElevated.false_negatives + atLeastElevated.true_negatives,
      failures: atLeastElevated.false_negatives,
    },
  };
}

/** The rows of a checked file as CSV, in the same units and with the same names as the input. */
export function toCsv(rows) {
  const columns = ['line', ...MEASUREMENTS.map(({ name }) => name), 'risk', 'score', 'model_version'];
  return [columns.join(','), ...rows.map((row) => columns.map((column) => row[column]).join(','))].join('\r\n');
}
