import { useApi } from './api.js';
import { number, percent, score } from './format.js';
import { Problem, Time } from './ui.jsx';

const KINDS = {
  PWF: ['Power', 'Too little or too much power for the job'],
  HDF: ['Heat', 'Too little cooling at low speed'],
  OSF: ['Overstrain', 'Worn tool and high torque together'],
  TWF: ['Tool wear', 'A worn tool breaks at a random moment'],
  RNF: ['Random', 'No cause in the data'],
  'none given': ['Not stated', 'The dataset gives no cause'],
};

export default function ModelPage() {
  const { data: card, error } = useApi('/model');
  if (!card) return <Problem>{error}</Problem>;
  const { test, training } = card;
  return (
    <>
      <h1>Model and limits</h1>
      <p>
        {card.family}, version <code>{card.version}</code>. It learned from {number(training.records)} records of the
        AI4I 2020 dataset, {number(training.failures)} of them failures.
      </p>

      <section>
        <h2>What it cannot do</h2>
        <ul className="limits">
          <li><strong>Vouch for a real machine.</strong> A program invented the data, and fixed rules decided about most failures. Good results mostly show that the model found those rules again.</li>
          <li><strong>Recognise a kind of failure it has not seen.</strong> All heat failures of the dataset happen in one hot period. A model trained without that period missed almost all of them.</li>
          <li><strong>Promise anything for other machines or a later time.</strong> The test records were picked at random from the same simulated process.</li>
          <li><strong>Notice a trend.</strong> It judges every reading by itself, so near a limit the risk can jump back and forth.</li>
          <li><strong>Know the product.</strong> How much strain is too much depends on the product type, which is not among the five measurements.</li>
        </ul>
      </section>

      {test ? <TestResults test={test} thresholds={card.thresholds} /> : <p className="notice">This model has not been tested yet.</p>}

      <section>
        <h2>Compared with other models</h2>
        <p>
          On training records that each model had not seen. Average precision is 1 for a perfect ranking and about{' '}
          {score(training.failures / training.records)} for guessing. The chosen model is the smallest one whose
          distance to the best may be chance.
        </p>
        <div className="scroll">
          <table>
            <thead><tr><th>Model</th><th className="number">Average precision</th><th className="number">Precision</th><th className="number">Recall</th><th className="number">Size (KB)</th></tr></thead>
            <tbody>
              {card.validation.map((row) => (
                <tr key={row.family} className={row.chosen ? 'chosen' : undefined}>
                  <td>{row.family}{row.chosen && ' (chosen)'}{row.family === 'Alarm limits' && ' (baseline, no learning)'}</td>
                  <td className="number">{number(row.average_precision, 2)}</td>
                  <td className="number">{percent(row.at_high.precision)}</td>
                  <td className="number">{percent(row.at_high.recall)}</td>
                  <td className="number">{row.size_kb < 10 ? number(row.size_kb, 1) : number(row.size_kb)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Versions used so far</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Version</th><th>First used</th><th className="number">Readings checked</th></tr></thead>
            <tbody>
              {card.versions.map((version) => (
                <tr key={version.version}>
                  <td><code>{version.version}</code></td>
                  <td><Time at={version.registered_at} day /></td>
                  <td className="number">{number(version.predictions)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

const range = ([low, high]) => `${percent(low)} to ${percent(high)}`;

function TestResults({ test, thresholds }) {
  const { at_high: high, at_elevated: elevated, baseline_at_high: baseline } = test;
  const kinds = Object.entries(test.found_by_failure_mode).filter(([, { failures }]) => failures > 0);
  return (
    <>
      <section>
        <h2>Results on {number(test.records)} test records</h2>
        <p>
          The test records were used once, after everything was decided. {number(test.failures)} of them are failures.
          Always answering “normal” would be right in {percent(test.always_normal_accuracy, 1)} of the cases and find no
          failure, so accuracy says little here.
        </p>
        <div className="columns">
          <div className="scroll">
            <table className="matrix">
              <thead><tr><td /><th className="number">High risk</th><th className="number">Not high</th></tr></thead>
              <tbody>
                <tr><th>Failure</th><td className="number">{number(high.true_positives)} found</td><td className="number">{number(high.false_negatives)} missed</td></tr>
                <tr><th>No failure</th><td className="number">{number(high.false_positives)} false alarms</td><td className="number">{number(high.true_negatives)} right</td></tr>
              </tbody>
            </table>
          </div>
          <dl>
            <div><dt>Precision</dt><dd><strong>{percent(high.precision)}</strong> of the high-risk records were failures ({range(high.precision_95)})</dd></div>
            <div><dt>Recall</dt><dd><strong>{percent(high.recall)}</strong> of the failures were found ({range(high.recall_95)})</dd></div>
            <div><dt>Baseline</dt><dd>Fixed alarm limits: precision {percent(baseline.precision)}, recall {percent(baseline.recall)}</dd></div>
          </dl>
        </div>
        <p className="small muted">In brackets: 95% confidence intervals. They are wide, because failures are rare.</p>
        <p>
          High risk starts at a score of {score(thresholds.high)}. Elevated risk starts at {score(thresholds.elevated)}.
          Both together contain {percent(elevated.recall)} of the failures, but only {percent(elevated.precision)} of those
          records were failures.
        </p>
      </section>

      <section>
        <h2>Which failures it finds</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Kind</th><th>Cause in the dataset</th><th className="number">In the test</th><th className="number">High risk</th><th className="number">High or elevated</th></tr></thead>
            <tbody>
              {kinds.map(([kind, found]) => (
                <tr key={kind}>
                  <td>{KINDS[kind][0]}</td><td>{KINDS[kind][1]}</td>
                  <td className="number">{found.failures}</td><td className="number">{found.high}</td><td className="number">{found.elevated}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="small muted">A failure can be of more than one kind.</p>
      </section>
    </>
  );
}
