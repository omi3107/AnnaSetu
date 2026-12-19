import { useContext, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { DecisionSheet, type DecisionBody } from '../food-safety';
import { SplitStep } from './SplitStep';
import { CHECKLIST_ITEMS, type ChecklistItem, HOLDING_STATES, type Job, JobsApiContext } from './jobsApi';

type Answers = Partial<Record<ChecklistItem, boolean>>;

/** Pickup Checklist: 5 Yes/No + Holding State + actual Plates, then the Decision (D89).
 *  A "No" shows Caution with its Reason; it never blocks. */
export function PickupSheet({
  job,
  onDone,
  onBack,
  onSplitRecorded = onDone,
}: {
  job: Job;
  onDone: () => void;
  onBack: () => void;
  onSplitRecorded?: () => void;
}) {
  const { t } = useTranslation();
  const jobsApi = useContext(JobsApiContext);
  const [answers, setAnswers] = useState<Answers>({});
  const [holding, setHolding] = useState<(typeof HOLDING_STATES)[number] | ''>('');
  const [plates, setPlates] = useState(job.plates);
  const answered = CHECKLIST_ITEMS.every((k) => answers[k] !== undefined);
  const noes = CHECKLIST_ITEMS.filter((k) => answers[k] === false);
  const platesOk = Number.isInteger(plates) && plates >= 1 && plates <= job.plates;
  const [splitDone, setSplitDone] = useState(false);
  const splitPending = !!job.split?.duty && !splitDone;
  const ready = answered && holding !== '' && platesOk;

  async function decide(body: DecisionBody) {
    await jobsApi.pickup(job.jobId, {
      ...body,
      checklist: answers as Record<ChecklistItem, boolean>,
      holdingState: holding as (typeof HOLDING_STATES)[number],
      ...(body.decision === 'REJECT' ? {} : { platesActual: plates }),
    });
    onDone();
  }

  return (
    <section className="jt-page">
      <button type="button" onClick={onBack}>
        {t('offers.back')}
      </button>
      <h1>{t('jobs.pickup.title')}</h1>
      {!splitDone && (
        <SplitStep
          job={job}
          onRecorded={() => {
            setSplitDone(true);
            onSplitRecorded();
          }}
        />
      )}
      {splitDone && <p role="status">{t('jobs.split.recorded')}</p>}
      {CHECKLIST_ITEMS.map((k) => (
        <fieldset key={k}>
          <legend>{t(`jobs.pickup.items.${k}`)}</legend>
          <label>
            <input type="radio" name={k} checked={answers[k] === true} onChange={() => setAnswers({ ...answers, [k]: true })} />
            {t('jobs.pickup.yes')}
          </label>
          <label>
            <input type="radio" name={k} checked={answers[k] === false} onChange={() => setAnswers({ ...answers, [k]: false })} />
            {t('jobs.pickup.no')}
          </label>
        </fieldset>
      ))}
      <label>
        {t('listing.holding.label')}
        <select value={holding} onChange={(e) => setHolding(e.target.value as (typeof HOLDING_STATES)[number])}>
          <option value="">—</option>
          {HOLDING_STATES.map((h) => (
            <option key={h} value={h}>
              {t(`listing.holding.${h}`)}
            </option>
          ))}
        </select>
      </label>
      <label>
        {t('jobs.pickup.plates')}
        <input
          type="number"
          min={1}
          max={job.plates}
          value={Number.isNaN(plates) ? '' : plates}
          onChange={(e) => setPlates(e.target.valueAsNumber)}
        />
      </label>
      {!platesOk && <p role="alert">{t('jobs.range', { min: 1, max: job.plates })}</p>}
      {noes.length > 0 && (
        <div role="note" className="jt-notice">
          <p>{t('jobs.pickup.caution')}</p>
          <ul>
            {noes.map((k) => (
              <li key={k}>{t(`jobs.pickup.failed.${k}`)}</li>
            ))}
          </ul>
        </div>
      )}
      {splitPending && <p>{t('jobs.split.first')}</p>}
      {ready ? (
        <DecisionSheet verdict={job.verdict} expired={job.expired} onDecide={decide} onRefresh={onDone} />
      ) : (
        <p>{t('jobs.pickup.finish')}</p>
      )}
    </section>
  );
}
