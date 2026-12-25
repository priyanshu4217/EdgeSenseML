import { cleanup, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import Machines, { headline, stateOf } from './Machines.jsx';

const reading = (id, risk, second = id) => ({
  id, risk, score: risk === 'high' ? 0.9 : 0.01, created_at: `2026-12-25T10:00:${String(second).padStart(2, '0')}+00:00`,
  air_temperature_k: 300, process_temperature_k: 310, rotational_speed_rpm: 1500, torque_nm: 40 + id, tool_wear_min: id,
  outside_range: [],
});

function show(answer) {
  vi.stubGlobal('fetch', vi.fn(async () => answer));
  render(<MemoryRouter><Machines /></MemoryRouter>);
}
const ok = (body) => ({ ok: true, json: async () => body });

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test('a machine that stopped sending is silent, whatever its last reading said', () => {
  const machine = { readings: [reading(1, 'low')] };
  expect(stateOf(machine, '2026-12-25T10:00:30+00:00')).toBe('low');
  expect(stateOf(machine, '2026-12-25T10:05:00+00:00')).toBe('silent');
});

test('the headline says what needs attention', () => {
  const state = (device, value) => ({ device, state: value });
  expect(headline([state('mill-1', 'low'), state('mill-2', 'high')])).toBe('mill-2 is at high risk');
  expect(headline([state('a', 'high'), state('b', 'high'), state('c', 'high')])).toBe('a, b and c are at high risk');
  expect(headline([state('mill-1', 'elevated')])).toBe('No machine is at high risk');
  expect(headline([state('mill-1', 'silent')])).toBe('No machine is sending readings');
});

test('shows every machine and the measurements of the first one', async () => {
  show(ok({
    now: '2026-12-25T10:00:10+00:00',
    devices: [{ device: 'mill-1', readings: [reading(1, 'low'), reading(2, 'high')] }, { device: 'mill-2', readings: [reading(3, 'low')] }],
  }));
  expect(await screen.findByRole('heading', { level: 1, name: 'mill-1 is at high risk' })).toBeTruthy();
  expect(screen.getAllByRole('button').map((button) => button.getAttribute('aria-pressed'))).toEqual(['true', 'false']);
  expect(screen.getByText('Torque').parentElement.textContent).toContain('42.0');
});

test('without machines it says how to start the simulator', async () => {
  show(ok({ now: '2026-12-25T10:00:10+00:00', devices: [] }));
  expect(await screen.findByText('docker compose run --rm simulator')).toBeTruthy();
});

test('an unreachable server is reported', async () => {
  show({ ok: false, status: 503, json: async () => ({ error: 'The database cannot be reached. Nothing was saved.' }) });
  expect((await screen.findByRole('alert')).textContent).toContain('The database cannot be reached');
});
