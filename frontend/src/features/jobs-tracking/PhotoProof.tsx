import { useContext, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { JobsApiContext, type PhotoOrReason } from './jobsApi';

/** Camera input, or "Can't take photo" + Reason (Split Proof, Hand-over; D89). */
export function PhotoProof({
  jobId,
  kind,
  takeLabel,
  onSend,
}: {
  jobId: string;
  kind: 'SPLIT_PROOF' | 'HANDOVER';
  takeLabel: string;
  onSend: (body: PhotoOrReason) => Promise<void>;
}) {
  const { t } = useTranslation();
  const jobsApi = useContext(JobsApiContext);
  const [cannot, setCannot] = useState(false);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  async function run(step: () => Promise<void>) {
    setBusy(true);
    setFailed(false);
    try {
      await step();
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  function onPhoto(file: File | undefined) {
    if (!file) return;
    void run(async () => onSend({ photoKey: await jobsApi.uploadPhoto(jobId, kind, file) }));
  }

  return (
    <>
      <label>
        {takeLabel}
        <input type="file" accept="image/*" capture="environment" disabled={busy} onChange={(e) => onPhoto(e.target.files?.[0])} />
      </label>
      {cannot ? (
        <>
          <label>
            {t('jobs.split.whyNoPhoto')}
            <input value={reason} onChange={(e) => setReason(e.target.value)} />
          </label>
          <button type="button" disabled={busy || !reason.trim()} onClick={() => void run(() => onSend({ cannotPhotograph: reason.trim() }))}>
            {t('jobs.split.sendReason')}
          </button>
        </>
      ) : (
        <button type="button" onClick={() => setCannot(true)}>
          {t('jobs.split.cannot')}
        </button>
      )}
      {failed && <p role="alert">{t('jobs.failed')}</p>}
    </>
  );
}
