import { useState } from 'react';
import { checkFile, checkReading, useApi } from './api.js';
import { categoriesInTest, celsius, MEASUREMENTS, nameOf, number, RISKS, score, toCsv } from './format.js';
import ReadingTable from './ReadingTable.jsx';
import { OutsideRange, Problem, Risk } from './ui.jsx';

const EXAMPLES = {
  'Ordinary job': ['298.4', '308.9', '1496', '40.2', '12'],
  'Too little cooling': ['302.4', '310.2', '1318', '54.6', '60'],
  'Too much torque': ['300.2', '310.4', '1287', '71.3', '30'],
  'Worn tool': ['300.8', '310.7', '1512', '39.6', '212'],
};
const toForm = (values) => Object.fromEntries(MEASUREMENTS.map(({ name }, index) => [name, values[index]]));
const EMPTY = toForm(['', '', '', '', '']);

/** What was typed, as the API expects it. Text that is not a number is sent as it is, and the API says what is wrong. */
export function toReading(form) {
  return Object.fromEntries(Object.entries(form).map(([name, text]) => {
    const trimmed = text.trim();
    return [name, trimmed === '' ? null : Number.isNaN(Number(trimmed)) ? trimmed : Number(trimmed)];
  }));
}

export default function CheckPage() {
  const { data: model } = useApi('/model');
  return (
    <>
      <h1>Check a reading</h1>
      <SingleReading model={model} />
      <FileCheck />
    </>
  );
}

function SingleReading({ model }) {
  const [form, setForm] = useState(EMPTY);
  const [state, setState] = useState({});

  function change(next) {
    setForm(next);
    // A result belongs to the values it was made from.
    setState({});
  }

  async function submit(event) {
    event.preventDefault();
    setState({ busy: true });
    try {
      setState({ result: await checkReading(toReading(form)) });
    } catch (error) {
      setState({ error });
    }
  }

  return (
    <section className="columns">
      <form onSubmit={submit} noValidate>
        <p className="examples">
          Fill in an example:{' '}
          {Object.entries(EXAMPLES).map(([name, values]) => (
            <button key={name} type="button" className="quiet" onClick={() => change(toForm(values))}>{name}</button>
          ))}
        </p>
        {MEASUREMENTS.map(({ name, label, unit }) => {
          const problem = state.error?.fields[name];
          const hint = unit === 'K' && celsius(form[name]);
          return (
            <div className="field" key={name}>
              <label htmlFor={name}>{label}</label>
              <div className="input">
                <input
                  id={name}
                  inputMode="decimal"
                  autoComplete="off"
                  value={form[name]}
                  onChange={(event) => change({ ...form, [name]: event.target.value })}
                  aria-invalid={Boolean(problem)}
                  aria-describedby={problem ? `${name}-problem` : undefined}
                />
                <span className="unit">{unit}{hint && `, ${hint}`}</span>
              </div>
              {problem && <p className="field-problem" id={`${name}-problem`}>{problem}</p>}
            </div>
          );
        })}
        <button type="submit" className="primary" disabled={state.busy}>{state.busy ? 'Checking' : 'Check reading'}</button>
      </form>
      <div aria-live="polite">
        <Problem>{state.error?.message}</Problem>
        {state.result
          ? <Result result={state.result} model={model} />
          : !state.error && <p className="muted placeholder">The result appears here.</p>}
      </div>
    </section>
  );
}

export function Result({ result, model }) {
  return (
    <article className="result">
      <p className="verdict"><Risk risk={result.risk} /></p>
      {model && <Scale value={result.score} thresholds={model.thresholds} />}
      {model?.test && <Meaning risk={result.risk} test={model.test} />}
      <OutsideRange names={result.outside_range} />
      <p className="small muted">{result.note}</p>
      <p className="small muted">Model version <code>{result.model_version}</code></p>
    </article>
  );
}

function Meaning({ risk, test }) {
  const { records, failures } = categoriesInTest(test)[risk];
  return (
    <p>
      In the test with {number(test.records)} synthetic records, {number(records)} were in this category, and{' '}
      {number(failures)} of them {failures === 1 ? 'was a failure' : 'were failures'}.
    </p>
  );
}

/** The three categories get equal space, because "low" ends at a score of about 0.02 and would be invisible otherwise. */
export function Scale({ value, thresholds: { elevated, high } }) {
  const borders = [0, elevated, high, 1];
  const zone = value >= high ? 2 : value >= elevated ? 1 : 0;
  const inside = (value - borders[zone]) / (borders[zone + 1] - borders[zone]);
  return (
    <div className="scale" role="img" aria-label={`Score ${score(value)} on a scale from 0 to 1. Elevated risk starts at ${score(elevated)}, high risk at ${score(high)}.`}>
      <span className="value" style={{ left: `${((zone + inside) / 3) * 100}%` }}>{score(value)}</span>
      <span className="zones">{Object.keys(RISKS).map((risk) => <i key={risk} className={risk} />)}</span>
      <span className="borders"><span>0</span><span>{score(elevated)}</span><span>{score(high)}</span><span>1</span></span>
    </div>
  );
}

function FileCheck() {
  const [file, setFile] = useState(null);
  const [state, setState] = useState({});

  async function submit(event) {
    event.preventDefault();
    setState({ busy: true });
    try {
      setState({ answer: await checkFile(file) });
    } catch (error) {
      setState({ error });
    }
  }

  return (
    <section aria-labelledby="file-heading">
      <h2 id="file-heading">Check a file</h2>
      <p>
        A CSV file with one reading per line, up to 10,000. The first line names the
        columns. <a href="/example.csv" download>Download an example</a>
      </p>
      <form className="upload" onSubmit={submit}>
        <input
          type="file"
          accept=".csv,text/csv"
          aria-label="CSV file"
          onChange={(event) => { setFile(event.target.files[0] ?? null); setState({}); }}
        />
        <button type="submit" className="primary" disabled={!file || state.busy}>{state.busy ? 'Checking' : 'Check file'}</button>
      </form>
      <div aria-live="polite">
        <Problem>{state.error?.message}</Problem>
        {state.answer && <FileResult answer={state.answer} />}
      </div>
    </section>
  );
}

const FIRST = 25;

export function FileResult({ answer: { results, problems, ignored_columns: ignored } }) {
  const [all, setAll] = useState(false);
  const sorted = results.toSorted((a, b) => b.score - a.score);
  const count = (risk) => results.filter((row) => row.risk === risk).length;

  function download() {
    const url = URL.createObjectURL(new Blob([toCsv(results)], { type: 'text/csv' }));
    Object.assign(document.createElement('a'), { href: url, download: 'edgesense-results.csv' }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <>
      <p className="counts">
        <strong>{number(results.length)} {results.length === 1 ? 'reading' : 'readings'} checked.</strong>
        {['high', 'elevated', 'low'].map((risk) => <Risk key={risk} risk={risk}>{number(count(risk))} {risk}</Risk>)}
        {results.length > 0 && <button type="button" onClick={download}>Download results</button>}
      </p>
      {ignored.length > 0 && <p className="small muted">Not used by the model: {ignored.join(', ')}.</p>}
      {problems.length > 0 && (
        <details className="notice" open={problems.length <= 5}>
          <summary>{number(problems.length)} {problems.length === 1 ? 'line was' : 'lines were'} not checked</summary>
          <ul>
            {problems.slice(0, 50).map(({ line, fields }) => (
              <li key={line}>Line {line}: {Object.entries(fields).map(([name, problem]) => `${nameOf(name)}: ${problem}`).join(' ')}</li>
            ))}
          </ul>
          {problems.length > 50 && <p>And {number(problems.length - 50)} more.</p>}
        </details>
      )}
      {results.length > 0 && (
        <>
          <ReadingTable
            rows={all ? sorted : sorted.slice(0, FIRST)}
            first={{ heading: 'Line', cell: (row) => row.line, className: 'number' }}
          />
          {!all && sorted.length > FIRST && (
            <button type="button" onClick={() => setAll(true)}>Show all {number(sorted.length)}, riskiest first</button>
          )}
        </>
      )}
    </>
  );
}
