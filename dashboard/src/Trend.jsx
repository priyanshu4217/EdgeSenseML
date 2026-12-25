import { number } from './format.js';

/**
 * One measurement over the latest readings. High-risk readings are marked. The parent holds the active position, so all
 * charts of a machine show the same moment.
 */
export default function Trend({ measurement, readings, active, onActive }) {
  const { name, label, unit, digits } = measurement;
  const values = readings.map((reading) => reading[name]);
  const low = Math.min(...values);
  const high = Math.max(...values);
  const span = high - low || 1;
  const x = (index) => (readings.length > 1 ? (index / (readings.length - 1)) * 100 : 100);
  const y = (value) => 92 - ((value - low) / span) * 84;
  const shown = active ?? readings.length - 1;

  function move(event) {
    const box = event.currentTarget.getBoundingClientRect();
    const position = Math.round(((event.clientX - box.left) / box.width) * (readings.length - 1));
    onActive(Math.min(Math.max(position, 0), readings.length - 1));
  }

  return (
    <figure className="trend">
      <figcaption>
        {label}
        <span className="figure">{number(values[shown], digits)} <small>{unit}</small></span>
      </figcaption>
      <div className="plot" onPointerMove={move} onPointerLeave={() => onActive(null)}>
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          <polyline points={values.map((value, index) => `${x(index)},${y(value)}`).join(' ')} />
        </svg>
        {active !== null && <span className="crosshair" style={{ left: `${x(active)}%` }} />}
        {readings.map((reading, index) => reading.risk === 'high' && (
          <span key={reading.id} className="mark" style={{ left: `${x(index)}%`, top: `${y(values[index])}%` }} />
        ))}
      </div>
      <p className="extent"><span>Lowest {number(low, digits)}</span><span>Highest {number(high, digits)}</span></p>
    </figure>
  );
}
