import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import CheckPage, { FileResult, Scale, toReading } from './CheckPage.jsx';

const measurements = {
  air_temperature_k: 302.4, process_temperature_k: 310.2, rotational_speed_rpm: 1318, torque_nm: 54.6, tool_wear_min: 60,
};
const row = (id, risk, score, extra) => ({ id, line: id + 1, risk, score, outside_range: [], model_version: 'v1', ...measurements, ...extra });

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function open(answerToCheck) {
  const requests = [];
  vi.stubGlobal('fetch', vi.fn(async (path, options) => {
    if (path === '/api/model') return { ok: true, json: async () => ({ thresholds: { elevated: 0.024, high: 0.5 }, test: null }) };
    requests.push(JSON.parse(options.body));
    return answerToCheck;
  }));
  render(<MemoryRouter><CheckPage /></MemoryRouter>);
  return requests;
}

test('what was typed is sent as numbers, and anything else as it is', () => {
  expect(toReading({ a: ' 298.1 ', b: '', c: '1,551' })).toEqual({ a: 298.1, b: null, c: '1,551' });
});

test('a reading is checked and the result shows risk, version and the note', async () => {
  const requests = open({ ok: true, json: async () => row(1, 'high', 0.93, { note: 'Demonstration.' }) });
  fireEvent.click(screen.getByRole('button', { name: 'Too little cooling' }));
  fireEvent.click(screen.getByRole('button', { name: 'Check reading' }));
  expect(await screen.findByText('High risk')).toBeTruthy();
  expect(screen.getByText('v1')).toBeTruthy();
  expect(screen.getByText('Demonstration.')).toBeTruthy();
  expect(requests).toEqual([measurements]);

  // An old result must not stay next to new values.
  fireEvent.change(screen.getByLabelText('Torque'), { target: { value: '30' } });
  expect(screen.queryByText('High risk')).toBeNull();
});

test('a problem is shown at the field it belongs to', async () => {
  open({
    ok: false, status: 400,
    json: async () => ({ error: 'Some measurements are missing or not plausible.', fields: { torque_nm: 'Is missing.' } }),
  });
  fireEvent.click(screen.getByRole('button', { name: 'Check reading' }));
  expect(await screen.findByText('Is missing.')).toBeTruthy();
  expect(screen.getByLabelText('Torque').getAttribute('aria-invalid')).toBe('true');
  expect(screen.getByLabelText('Tool wear').getAttribute('aria-invalid')).toBe('false');
});

test('a checked file lists the riskiest rows first, the lines with problems and the unused columns', () => {
  render(<FileResult answer={{
    results: [row(1, 'low', 0.01), row(2, 'high', 0.9), row(3, 'elevated', 0.1, { outside_range: ['torque_nm'] })],
    problems: [{ line: 5, fields: { torque_nm: 'Enter a number.' } }],
    ignored_columns: ['Machine failure'],
  }} />);
  expect(screen.getAllByRole('row').slice(1).map((line) => line.firstChild.textContent)).toEqual(['3', '4', '2']);
  expect(screen.getByText('Line 5: Torque: Enter a number.')).toBeTruthy();
  expect(screen.getByText('Not used by the model: Machine failure.')).toBeTruthy();
  expect(screen.getByText(/Unlike anything in the training data, so/)).toBeTruthy();
});

test('the scale gives each category a third', () => {
  const at = (value) => {
    const { container } = render(<Scale value={value} thresholds={{ elevated: 0.02, high: 0.5 }} />);
    return parseFloat(container.querySelector('.value').style.left);
  };
  expect(at(0.01)).toBeCloseTo(100 / 6);
  expect(at(0.5)).toBeCloseTo(200 / 3);
  expect(at(1)).toBeCloseTo(100);
});
