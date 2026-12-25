import { useState } from 'react';
import { clock, dayAndTime, list, nameOf, RISKS, score } from './format.js';

export function Time({ at, day }) {
  return <time dateTime={at} title={dayAndTime(at)}>{day ? dayAndTime(at) : clock(at)}</time>;
}

const SYMBOLS = {
  low: <path d="M2.5 7.5 5.6 10.6 11.5 3.8" />,
  elevated: <path d="M7 2.5v6M7 11.4v.2" />,
  high: <path d="M7 1.2 13.4 12.4H.6zM7 5.2v3.3M7 10.3v.3" />,
  silent: <path d="M3 3l8 8M11 3l-8 8" />,
};

/** A risk is always a symbol and words. The colour only helps. */
export function Risk({ risk, children }) {
  return (
    <span className={`risk ${risk}`}>
      <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">{SYMBOLS[risk]}</svg>
      {children ?? RISKS[risk]}
    </span>
  );
}

/** One bar per reading, oldest first. Height and colour both show the category. */
export function RiskStrip({ readings, length = 60, active, onActive }) {
  const empty = Math.max(0, length - readings.length);
  return (
    <span className="strip" aria-hidden="true" onPointerLeave={() => onActive?.(null)}>
      {Array.from({ length: empty }, (_, index) => <i key={`empty-${index}`} />)}
      {readings.map((reading, index) => (
        <i
          key={reading.id}
          className={`${reading.risk}${active === index ? ' active' : ''}`}
          title={onActive ? undefined : `${clock(reading.created_at)}: ${RISKS[reading.risk].toLowerCase()}, ${score(reading.score)}`}
          onPointerEnter={() => onActive?.(index)}
        />
      ))}
    </span>
  );
}

export function OutsideRange({ names }) {
  if (names.length === 0) return null;
  return (
    <p className="notice">
      <strong>Unlike anything in the training data: {list(names.map(nameOf)).toLowerCase()}.</strong> The model never saw
      such values, so this result means little.
    </p>
  );
}

export function Problem({ children }) {
  return children ? <p className="notice" role="alert"><strong>{children}</strong></p> : null;
}

export function Command({ children }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    await navigator.clipboard.writeText(children);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }
  return (
    <div className="command">
      <code>{children}</code>
      <button type="button" onClick={copy}>{copied ? 'Copied' : 'Copy'}</button>
    </div>
  );
}
