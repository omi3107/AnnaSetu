import { useCallback, useContext, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ApiError } from '../../lib/api';
import { realtime, type RealtimeClient, useLiveResource } from '../../lib/realtime';
import { AvailabilityToggle, HYGIENE_RULES, RolesApiContext, useAuth } from '../accounts-roles';
import { SpoilageClock } from '../food-safety';
import { DeliveryCard } from './DeliveryCard';
import { JobScreen } from './JobScreen';
import { OrgJobsMap } from './OrgJobsMap';
import { OutcomeCard } from './OutcomeCard';
import { TrackingList } from './TrackingList';
import { ACTIVE_JOB_STATES, type Job, JobsApiContext, type OpenShare, type OpenShares } from './jobsApi';
import './jobs.css';

type Load = 'loading' | 'ready' | 'error';

/** Jobs by role: Volunteer home, or Jobs coming to a Site (spec: docs/specs/jobs-tracking.md). */
export function JobsPage() {
  const { activeRole } = useAuth();
  if (activeRole?.role === 'SITE_INCHARGE') return <SiteJobs siteId={activeRole.scopeId ?? ''} />;
  if (activeRole?.role === 'ORG_ADMIN') {
    return (
      <section className="jt-page">
        <OrgJobsMap orgId={activeRole.scopeId ?? ''} />
      </section>
    );
  }
  return <VolunteerJobs />;
}

/** Site In-charge: Volunteers on the delivery leg and Jobs to confirm. */
function SiteJobs({ siteId }: { siteId: string }) {
  const { t } = useTranslation();
  const jobsApi = useContext(JobsApiContext);
  const load = useCallback(() => jobsApi.siteJobs(siteId), [jobsApi, siteId]);
  return (
    <section className="jt-page">
      <h1>{t('jobs.incoming')}</h1>
      <TrackingList load={load} subject={{ inbox: true }} watchJobs actions={(job, refresh) => (
          <>
            <DeliveryCard job={job} onChanged={refresh} />
            <OutcomeCard job={job} onChanged={refresh} />
          </>
        )} />
    </section>
  );
}

/** Volunteer home: open Shares, Claim, current Job. */
function VolunteerJobs({ client = realtime }: { client?: RealtimeClient }) {
  const { t } = useTranslation();
  const { activeRole } = useAuth();
  const jobsApi = useContext(JobsApiContext);
  const orgId = activeRole?.role === 'VOLUNTEER' ? activeRole.scopeId : null;
  const [load, setLoad] = useState<Load>('loading');
  const [data, setData] = useState<OpenShares | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [claiming, setClaiming] = useState<OpenShare | null>(null);
  const [training, setTraining] = useState(false);
  const [taken, setTaken] = useState(false);
  const [thanks, setThanks] = useState<Job | null>(null);

  const refresh = useCallback(async () => {
    if (!orgId) return;
    try {
      const [shares, jobs] = await Promise.all([jobsApi.openShares(orgId), jobsApi.myJobs()]);
      setData(shares);
      const active = jobs.find((j) => ACTIVE_JOB_STATES.includes(j.state)) ?? null;
      setJob((prev) => {
        if (prev && !active) setThanks(jobs.find((j) => j.jobId === prev.jobId && j.state === 'DELIVERED') ?? null);
        return active;
      });
      setLoad('ready');
    } catch {
      setLoad((prev) => (prev === 'ready' ? prev : 'error'));
    }
  }, [jobsApi, orgId]);

  // New Shares arrive as notifications on the inbox socket; the current Job is watched
  // too. Polled every 5 s while the socket is down (D64). `refresh` sets the state.
  const tick = useCallback(async () => {
    await refresh();
    return true;
  }, [refresh]);
  useLiveResource(orgId ? { inbox: true } : null, tick, { client });
  const jobId = job?.jobId;
  useEffect(() => {
    if (!jobId) return;
    return client.subscribe({ jobId }, () => void refresh());
  }, [jobId, client, refresh]);

  if (!orgId) {
    return (
      <section className="jt-page">
        <h1>{t('pages.jobs.title')}</h1>
        <p>{t('jobs.needVolunteerRole')}</p>
      </section>
    );
  }
  if (load === 'loading') return <p className="jt-page" aria-busy="true">{t('jobs.loading')}</p>;
  if (load === 'error' || !data) {
    return (
      <section className="jt-page" role="alert">
        <p>{t('jobs.failed')}</p>
        <button type="button" onClick={() => void refresh()}>
          {t('foodSafety.retry')}
        </button>
      </section>
    );
  }
  if (job) return <JobScreen job={job} onChanged={() => void refresh()} />;
  if (training) {
    return (
      <TrainingScreen
        onDone={() => {
          setTraining(false);
          void refresh();
        }}
      />
    );
  }
  if (claiming) {
    return (
      <ClaimSheet
        share={claiming}
        capacity={data.capacityPlates}
        minClaim={data.minClaimPlates}
        onCancel={() => setClaiming(null)}
        onClaimed={(j) => {
          setClaiming(null);
          setJob(j);
        }}
        onTaken={() => {
          setClaiming(null);
          setTaken(true);
          void refresh();
        }}
        onTrainingNeeded={() => {
          setClaiming(null);
          setTraining(true);
        }}
      />
    );
  }
  return (
    <section className="jt-page">
      <h1>{t('pages.jobs.title')}</h1>
      {thanks && (
        <p role="status" className="jt-notice">
          {t('jobs.thanks', { count: thanks.platesDelivered ?? thanks.plates })}
        </p>
      )}
      <AvailabilityToggle />
      {taken && (
        <p role="status" className="jt-notice">
          {t('jobs.taken')}
        </p>
      )}
      {!data.available ? (
        <p>{t('jobs.turnOn')}</p>
      ) : data.items.length === 0 ? (
        <p>{t('jobs.none')}</p>
      ) : (
        <ul className="jt-list">
          {data.items.map((s) => (
            <li key={s.shareId}>
              <ShareCard
                share={s}
                onClaim={() => {
                  setTaken(false);
                  if (data.trainingCompleted) setClaiming(s);
                  else setTraining(true);
                }}
              />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function ShareCard({ share, onClaim }: { share: OpenShare; onClaim: () => void }) {
  const { t } = useTranslation();
  return (
    <article className="jt-card">
      <h2>{t('jobs.route', { from: share.pickupArea ?? '—', to: share.siteArea ?? '—' })}</h2>
      <p className="jt-chips">
        <span className="chip chip--warn">{t('jobs.unclaimed', { count: share.platesUnclaimed })}</span>
        {share.distanceKm != null && <span className="chip chip--quiet">{t('jobs.distance', { km: share.distanceKm })}</span>}
      </p>
      <p>{share.dishes.map((d) => d.name).filter(Boolean).join(', ')}</p>
      <SpoilageClock safeUntil={share.safeUntil} startedAt={share.acceptedAt} />
      <button type="button" className="primary" onClick={onClaim}>
        {t('jobs.claim')}
      </button>
    </article>
  );
}

interface ClaimProps {
  share: OpenShare;
  capacity: number | null;
  minClaim: number;
  onCancel: () => void;
  onClaimed: (job: Job) => void;
  onTaken: () => void;
  onTrainingNeeded: () => void;
}

/** Plates stepper: prefilled from the profile, min 10 unless fewer left, max unclaimed (D88). */
export function ClaimSheet({ share, capacity, minClaim, onCancel, onClaimed, onTaken, onTrainingNeeded }: ClaimProps) {
  const { t } = useTranslation();
  const jobsApi = useContext(JobsApiContext);
  const max = share.platesUnclaimed;
  const min = Math.min(minClaim, max);
  const [plates, setPlates] = useState(Math.max(min, Math.min(capacity ?? max, max)));
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const valid = Number.isInteger(plates) && plates >= min && plates <= max;

  async function submit() {
    setBusy(true);
    setFailed(false);
    try {
      onClaimed(await jobsApi.claim(share.shareId, plates));
    } catch (e) {
      if (e instanceof ApiError && e.code === 'PLATES_ALREADY_CLAIMED') onTaken();
      else if (e instanceof ApiError && e.code === 'TRAINING_REQUIRED') onTrainingNeeded();
      else setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="jt-page">
      <h1>{t('jobs.route', { from: share.pickupArea ?? '—', to: share.siteArea ?? '—' })}</h1>
      <label>
        {t('jobs.howMany')}
        <input
          type="number"
          min={min}
          max={max}
          value={Number.isNaN(plates) ? '' : plates}
          onChange={(e) => setPlates(e.target.valueAsNumber)}
        />
      </label>
      {!valid && (
        <p role="alert">{min === max ? t('jobs.takeAll', { count: max }) : t('jobs.range', { min, max })}</p>
      )}
      <button type="button" className="primary" disabled={!valid || busy} onClick={() => void submit()}>
        {t('jobs.confirmClaim', { count: Number.isNaN(plates) ? 0 : plates })}
      </button>
      <button type="button" onClick={onCancel}>
        {t('offers.back')}
      </button>
      {failed && <p role="alert">{t('jobs.failed')}</p>}
    </section>
  );
}

/** One-screen hygiene training before the first Claim (Stubbed, D20, D91). */
export function TrainingScreen({ onDone }: { onDone: () => void }) {
  const { t } = useTranslation();
  const rolesApi = useContext(RolesApiContext);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  return (
    <section className="jt-page">
      <h1>{t('setup.trainingTitle')}</h1>
      <ul>
        {HYGIENE_RULES.map((k) => (
          <li key={k}>{t(`setup.rules.${k}`)}</li>
        ))}
      </ul>
      <button
        type="button"
        className="primary"
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          setFailed(false);
          try {
            await rolesApi.completeTraining();
            onDone();
          } catch {
            setFailed(true);
          } finally {
            setBusy(false);
          }
        }}
      >
        {t('setup.readIt')}
      </button>
      {failed && <p role="alert">{t('setup.failed')}</p>}
    </section>
  );
}
