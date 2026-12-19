import { useContext } from 'react';
import { useTranslation } from 'react-i18next';
import { DecisionSheet, SpoilageClock } from '../food-safety';
import { type Job, JobsApiContext } from './jobsApi';

/** Site In-charge: confirm or reject a Hand-over (D46, D89). Only a confirmed Delivery
 *  counts as Meals Served; Expired food needs "I accept" + Reason. */
export function DeliveryCard({ job, onChanged }: { job: Job; onChanged: () => void }) {
  const { t } = useTranslation();
  const jobsApi = useContext(JobsApiContext);
  if (job.state !== 'HANDED_OVER') return null;
  return (
    <div className="jt-delivery" role="region" aria-label={t('jobs.delivery.title')}>
      <h3>{t('jobs.delivery.title')}</h3>
      {job.handoverPhotoUrl ? (
        <img src={job.handoverPhotoUrl} alt={t('jobs.delivery.photoAlt')} className="jt-photo" />
      ) : (
        job.handoverNoPhotoReason && <p>{t('jobs.delivery.noPhoto', { reason: job.handoverNoPhotoReason })}</p>
      )}
      <p>{t('jobs.plates', { count: job.platesActual ?? job.plates })}</p>
      <SpoilageClock safeUntil={job.safeUntil} startedAt={job.assignedAt} />
      <DecisionSheet
        verdict={job.verdict}
        expired={job.expired}
        onDecide={async (body) => {
          await jobsApi.confirmDelivery(job.jobId, body);
          onChanged();
        }}
        onRefresh={onChanged}
      />
    </div>
  );
}
