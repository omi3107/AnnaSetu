import { useContext, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { type Job, JobsApiContext } from './jobsApi';

const pct = (r: number) => Math.round(r * 100);

/** First Volunteer divides the Indivisible Dish by Share ratio and records proof; later
 *  Volunteers see the proof and their part (D74, D79, D89). Returns null when no split. */
export function SplitStep({ job, onRecorded }: { job: Job; onRecorded: () => void }) {
  const { t } = useTranslation();
  const jobsApi = useContext(JobsApiContext);
  const [cannot, setCannot] = useState(false);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const split = job.split;
  if (!split) return null;
  const parts = split.dishIds.map((d) => t('jobs.split.part', { dish: split.dishNames[d] ?? d, pct: pct(split.myRatios[d] ?? 0) }));

  async function send(body: { photoKey: string } | { cannotPhotograph: string }) {
    setBusy(true);
    setFailed(false);
    try {
      await jobsApi.splitProof(job.jobId, body);
      onRecorded();
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  async function onPhoto(file: File | undefined) {
    if (!file) return;
    setBusy(true);
    setFailed(false);
    try {
      const photoKey = await jobsApi.uploadPhoto(job.jobId, 'SPLIT_PROOF', file);
      await send({ photoKey });
    } catch {
      setFailed(true);
      setBusy(false);
    }
  }

  if (!split.duty) {
    return (
      <div className="jt-card">
        <p>{t('jobs.split.done', { parts: parts.join(', ') })}</p>
        {split.proofUrl ? (
          <img src={split.proofUrl} alt={t('jobs.split.proofAlt')} className="jt-photo" />
        ) : (
          split.cannotPhotographReason && <p>{t('jobs.split.noPhoto', { reason: split.cannotPhotographReason })}</p>
        )}
      </div>
    );
  }
  return (
    <div className="jt-card" role="region" aria-label={t('jobs.split.title')}>
      <h2>{t('jobs.split.title')}</h2>
      <p>{t('jobs.split.instructions', { parts: parts.join(', ') })}</p>
      <label>
        {t('jobs.split.takePhoto')}
        <input type="file" accept="image/*" capture="environment" disabled={busy} onChange={(e) => void onPhoto(e.target.files?.[0])} />
      </label>
      {cannot ? (
        <>
          <label>
            {t('jobs.split.whyNoPhoto')}
            <input value={reason} onChange={(e) => setReason(e.target.value)} />
          </label>
          <button type="button" disabled={busy || !reason.trim()} onClick={() => void send({ cannotPhotograph: reason.trim() })}>
            {t('jobs.split.sendReason')}
          </button>
        </>
      ) : (
        <button type="button" onClick={() => setCannot(true)}>
          {t('jobs.split.cannot')}
        </button>
      )}
      {failed && <p role="alert">{t('jobs.failed')}</p>}
    </div>
  );
}
