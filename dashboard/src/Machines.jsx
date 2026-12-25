import { useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import { useApi } from './api.js';
import { list, MEASUREMENTS, RISKS, score } from './format.js';
import Trend from './Trend.jsx';
import { Command, OutsideRange, Problem, Risk, RiskStrip, Time } from './ui.jsx';

const SILENT_AFTER_MS = 60_000;

/** The latest risk of a machine, or "silent". The last reading of a machine that stopped sending says nothing about now. */
export function stateOf({ readings }, now) {
  const latest = readings.at(-1);
  return Date.parse(now) - Date.parse(latest.created_at) > SILENT_AFTER_MS ? 'silent' : latest.risk;
}

export function headline(states) {
  const at = (wanted) => states.filter(({ state }) => state === wanted).map(({ device }) => device);
  const [high, silent] = [at('high'), at('silent')];
  if (high.length) return `${list(high)} ${high.length > 1 ? 'are' : 'is'} at high risk`;
  if (silent.length === states.length) return 'No machine is sending readings';
  return 'No machine is at high risk';
}

export default function Machines() {
  const { data, error } = useApi('/devices', 2000);
  const [params, setParams] = useSearchParams();

  if (!data) return error ? <Problem>{error} Trying again every few seconds.</Problem> : null;
  if (data.devices.length === 0) {
    return (
      <>
        <h1>No machine has sent a reading yet</h1>
        <p>The simulator pretends to be four milling machines. One stays healthy, three develop a fault again and again.</p>
        <Command>docker compose run --rm simulator</Command>
        <p>To try the model without a machine, <Link to="/check">check a single reading or a file</Link>.</p>
      </>
    );
  }

  const states = data.devices.map((device) => ({ ...device, state: stateOf(device, data.now) }));
  const selected = states.find(({ device }) => device === params.get('machine')) ?? states[0];
  return (
    <>
      <Problem>{error && `${error} These are the last known readings.`}</Problem>
      <h1>{headline(states)}</h1>
      <ul className="machines">
        {states.map(({ device, readings, state }) => (
          <li key={device}>
            <button
              type="button"
              aria-pressed={device === selected.device}
              onClick={() => setParams({ machine: device }, { replace: true })}
            >
              <span className="name">{device}</span>
              <Risk risk={state}>{state === 'silent' ? 'Silent' : RISKS[state]}</Risk>
              <RiskStrip readings={readings} />
              <span className="last"><Time at={readings.at(-1).created_at} /></span>
            </button>
          </li>
        ))}
      </ul>
      <p className="legend small">
        Latest 60 readings, newest on the right: <i className="low" /> low, <i className="elevated" /> elevated, <i className="high" /> high risk
      </p>
      <Details key={selected.device} machine={selected} />
    </>
  );
}

function Details({ machine: { device, readings, state } }) {
  // The reading under the pointer is remembered by id, because new readings shift the positions.
  const [activeId, setActiveId] = useState(null);
  const position = readings.findIndex(({ id }) => id === activeId);
  const active = position >= 0 ? position : null;
  const shown = readings[active ?? readings.length - 1];
  const setActive = (index) => setActiveId(index === null ? null : readings[index].id);

  function step(event) {
    const by = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!by) return;
    event.preventDefault();
    setActive(Math.min(Math.max((active ?? readings.length - 1) + by, 0), readings.length - 1));
  }

  return (
    <section aria-labelledby="details">
      <h2 id="details">{device}</h2>
      <p className="moment" aria-live={active === null ? 'off' : 'polite'}>
        {active === null ? (state === 'silent' ? 'Last reading before it went silent' : 'Latest reading') : 'Reading'} at <Time at={shown.created_at} />:{' '}
        <Risk risk={shown.risk} /> <span className="muted">Score {score(shown.score)}</span>
      </p>
      <OutsideRange names={shown.outside_range} />
      <div className="trends" tabIndex={0} role="group" aria-label={`Measurements of ${device}. Use the left and right arrow keys to go through the readings.`} onKeyDown={step} onBlur={() => setActive(null)}>
        {MEASUREMENTS.map((measurement) => (
          <Trend key={measurement.name} measurement={measurement} readings={readings} active={active} onActive={setActive} />
        ))}
      </div>
      <p className="legend small"><i className="mark" /> High-risk reading. <Link to="/history?source=device&risk=high">All high-risk readings</Link></p>
    </section>
  );
}
