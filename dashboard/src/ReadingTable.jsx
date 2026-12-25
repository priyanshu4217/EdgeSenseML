import { MEASUREMENTS, number, score } from './format.js';
import { Risk } from './ui.jsx';

/** Used for checked files and for the history. `first` and `last` are the columns that differ. */
export default function ReadingTable({ rows, first, last }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th className={first.className}>{first.heading}</th>
            <th>Risk</th>
            <th className="number">Score</th>
            {MEASUREMENTS.map(({ name, label, unit }) => <th key={name} className="number">{label} ({unit})</th>)}
            {last && <th>{last.heading}</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              <td className={first.className}>{first.cell(row)}</td>
              <td><Risk risk={row.risk} /></td>
              <td className="number">{score(row.score)}</td>
              {MEASUREMENTS.map(({ name, digits }) => (
                <td key={name} className="number">
                  {number(row[name], digits)}
                  {row.outside_range.includes(name) && <abbr title="Unlike anything in the training data">*</abbr>}
                </td>
              ))}
              {last && <td>{last.cell(row)}</td>}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.some((row) => row.outside_range.length > 0) && (
        <p className="small muted">* Unlike anything in the training data, so the result means little.</p>
      )}
    </div>
  );
}
