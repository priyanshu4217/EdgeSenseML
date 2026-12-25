import { categoriesInTest, celsius, score, toCsv } from './format.js';

test('small scores keep the decimals that matter', () => {
  expect(score(0.0241)).toBe('0.024');
  expect(score(0.4969866)).toBe('0.50');
});

test('kelvin is explained in degrees Celsius once it is a sensible number', () => {
  expect(celsius('298.15')).toBe('25.0 °C');
  expect(celsius('29')).toBeNull();
  expect(celsius('')).toBeNull();
  expect(celsius('abc')).toBeNull();
});

test('every test record is in exactly one category', () => {
  const categories = categoriesInTest({
    at_high: { true_positives: 53, false_positives: 3, false_negatives: 15, true_negatives: 1929 },
    at_elevated: { true_positives: 64, false_positives: 224, false_negatives: 4, true_negatives: 1708 },
  });
  expect(categories).toEqual({
    high: { records: 56, failures: 53 },
    elevated: { records: 232, failures: 11 },
    low: { records: 1712, failures: 4 },
  });
});

test('results can be downloaded with the names that an upload understands', () => {
  const row = {
    line: 2, air_temperature_k: 298.1, process_temperature_k: 308.6, rotational_speed_rpm: 1551, torque_nm: 42.8,
    tool_wear_min: 0, risk: 'low', score: 0.0059, model_version: 'v1',
  };
  expect(toCsv([row]).split('\r\n')).toEqual([
    'line,air_temperature_k,process_temperature_k,rotational_speed_rpm,torque_nm,tool_wear_min,risk,score,model_version',
    '2,298.1,308.6,1551,42.8,0,low,0.0059,v1',
  ]);
});
