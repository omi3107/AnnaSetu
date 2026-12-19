import { useContext } from 'react';
import { useTranslation } from 'react-i18next';
import { type Job, JobsApiContext } from './jobsApi';
import { PhotoProof } from './PhotoProof';

const pct = (r: number) => Math.round(r * 100);

/** First Volunteer divides the Indivisible Dish by Share ratio and records proof; later
 *  Volunteers see the proof and their part (D74, D79, D89). Returns null when no split. */
export function SplitStep({ job, onRecorded }: { job: Job; onRecorded: () => void }) {
  const { t } = useTranslation();
  const jobsApi = useContext(JobsApiContext);
  const split = job.split;
  if (!split) return null;
  const parts = split.dishIds.map((d) => t('jobs.split.part', { dish: split.dishNames[d] ?? d, pct: pct(split.myRatios[d] ?? 0) }));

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
      <PhotoProof
        jobId={job.jobId}
        kind="SPLIT_PROOF"
        takeLabel={t('jobs.split.takePhoto')}
        onSend={async (body) => {
          await jobsApi.splitProof(job.jobId, body);
          onRecorded();
        }}
      />
    </div>
  );
}
