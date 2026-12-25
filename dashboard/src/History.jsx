import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router';
import { api } from './api.js';
import { RISKS, SOURCES } from './format.js';
import ReadingTable from './ReadingTable.jsx';
import { Problem, Time } from './ui.jsx';

const PAGE = 50;

export default function History() {
  const [params, setParams] = useSearchParams();
  const [state, setState] = useState({ rows: null, more: false, error: null });
  const filter = params.toString();

  async function load(before) {
    const query = new URLSearchParams(filter);
    query.set('limit', PAGE);
    if (before) query.set('before', before);
    return api(`/predictions?${query}`);
  }

  useEffect(() => {
    let outdated = false;
    load().then(
      (rows) => !outdated && setState({ rows, more: rows.length === PAGE, error: null }),
      (error) => !outdated && setState({ rows: null, more: false, error: error.message }),
    );
    return () => { outdated = true; };
  }, [filter]);

  async function older() {
    try {
      const rows = await load(state.rows.at(-1).id);
      setState((last) => ({ rows: [...last.rows, ...rows], more: rows.length === PAGE, error: null }));
    } catch (error) {
      setState((last) => ({ ...last, error: error.message }));
    }
  }

  function choose(name, value) {
    const next = new URLSearchParams(params);
    if (value) next.set(name, value);
    else next.delete(name);
    setParams(next, { replace: true });
  }

  return (
    <>
      <h1>History</h1>
      <div className="filters">
        <Choice label="Risk" options={RISKS} value={params.get('risk')} onChange={(value) => choose('risk', value)} />
        <Choice label="Sent by" options={SOURCES} value={params.get('source')} onChange={(value) => choose('source', value)} />
      </div>
      <Problem>{state.error}</Problem>
      {state.rows?.length === 0 && <p>No reading matches.</p>}
      {state.rows?.length > 0 && (
        <ReadingTable
          rows={state.rows}
          first={{ heading: 'Time', cell: (row) => <Time at={row.created_at} day /> }}
          last={{ heading: 'Sent by', cell: (row) => row.device ?? SOURCES[row.source] }}
        />
      )}
      {state.more && <button type="button" onClick={older}>Show older</button>}
    </>
  );
}

function Choice({ label, options, value, onChange }) {
  return (
    <label>
      {label}
      <select value={value ?? ''} onChange={(event) => onChange(event.target.value)}>
        <option value="">All</option>
        {Object.entries(options).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
      </select>
    </label>
  );
}
