import { useCallback, useContext, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Timeline } from '../../design';
import { realtime, type RealtimeClient, useLiveResource } from '../../lib/realtime';
import { RemainderSheet } from './RemainderSheet';
import { ProgressApiContext } from './progressApi';
import './offers.css';

const OPEN_STATES = ['OPEN', 'PARTLY_MATCHED', 'MATCHED'];
const PLACED = ['ACCEPTED', 'COMPLETED'];

/** Donor: each Share's progress, the no-Site-left choice, withdraw and lower Plates (D75, D87). */
export function MatchingProgress({ listingId, client = realtime }: { listingId: string; client?: RealtimeClient }) {
  const { t } = useTranslation();
  const progressApi = useContext(ProgressApiContext);
  const [actionFailed, setActionFailed] = useState(false);
  const [reducing, setReducing] = useState(false);
  const [newPlates, setNewPlates] = useState(0);

  // Live while the socket is open (`listing.changed`), else polled every 5 s (D64).
  const load = useCallback(() => progressApi.get(listingId), [progressApi, listingId]);
  const live = useLiveResource({ listingId }, load, { client });
  const data = live.data ?? null;
  const failed = live.error !== undefined;
  const refresh = live.refresh;

  async function act(fn: () => Promise<void>) {
    setActionFailed(false);
    try {
      await fn();
      await refresh();
    } catch {
      setActionFailed(true);
    }
  }

  if (!data) {
    return failed ? (
      <section role="alert">
        <p>{t('progress.loadFailed')}</p>
        <button type="button" onClick={() => void refresh()}>
          {t('foodSafety.retry')}
        </button>
      </section>
    ) : null; // the page shows its own status while the first load runs
  }

  const { listing, shares } = data;
  if (listing.state === 'WITHDRAWN') return <p role="status">{t('progress.withdrawn')}</p>;
  const placed = shares.filter((s) => PLACED.includes(s.state)).reduce((n, s) => n + (s.platesAccepted ?? 0), 0);
  const waiting = listing.matching?.status === 'EXHAUSTED' || listing.matching?.remainderAction === 'DONOR_DECIDES';
  const replanning = shares.some((s) => s.state === 'REJECTED' || s.state === 'TIMED_OUT') && shares.some((s) => s.state === 'OFFERED');
  const canChange = OPEN_STATES.includes(listing.state);
  const valid = Number.isInteger(newPlates) && newPlates >= 1 && newPlates < listing.plates;

  return (
    <section className="mo-page" aria-labelledby="mo-progress-title">
      <h2 id="mo-progress-title">{t('progress.title')}</h2>
      <Timeline
        label={t('progress.title')}
        steps={[t('progress.step.listed'), t('progress.step.matched'), t('progress.step.pickedUp'), t('progress.step.delivered')]}
        current={listing.state === 'COMPLETED' ? 4 : listing.state === 'MATCHED' ? 1 : 0}
      />
      <p className="mo-placed">{t('progress.placed', { placed, total: listing.plates })}</p>
      <progress className="mo-bar" max={listing.plates} value={placed} aria-hidden="true" />
      {shares.length === 0 && !waiting && <p aria-busy="true">{t('progress.findingSites')}</p>}
      {replanning && <p role="status">{t('progress.replanning')}</p>}
      <ul className="mo-list">
        {shares.map((s) => (
          <li key={s.shareId} className={`mo-card${s.caution ? ' mo-card--caution' : ''}`}>
            <strong>{t('progress.share', { area: s.siteArea ?? '—', plates: s.platesAccepted ?? s.platesOffered })}</strong>
            <span className={`chip${PLACED.includes(s.state) ? ' chip--good' : s.state === 'OFFERED' ? ' chip--warn' : ' chip--quiet'}`}>
              {t(`progress.state.${s.state}`)}
            </span>
            {s.caution && <p className="mo-caution">{t('progress.caution')}</p>}
          </li>
        ))}
      </ul>
      {actionFailed && <p role="alert">{t('progress.failed')}</p>}
      {waiting && (listing.matching?.unplacedPlates ?? 0) > 0 && (
        <RemainderSheet
          plates={listing.matching!.unplacedPlates}
          onChoose={async (action, reason) => {
            await progressApi.remainder(listingId, action, reason);
            await refresh();
          }}
        />
      )}
      {canChange && (
        <>
          {reducing ? (
            <div>
              <label>
                {t('progress.reduceTo')}
                <input
                  type="number"
                  min={1}
                  max={listing.plates - 1}
                  value={Number.isNaN(newPlates) ? '' : newPlates}
                  onChange={(e) => setNewPlates(e.target.valueAsNumber)}
                />
              </label>
              {!valid && <p>{t('progress.reduceRange', { max: listing.plates - 1 })}</p>}
              <button
                type="button"
                disabled={!valid}
                onClick={() => void act(async () => {
                  await progressApi.reduce(listingId, newPlates);
                  setReducing(false);
                })}
              >
                {t('progress.reduceSave')}
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => {
                setNewPlates(listing.plates - 1);
                setReducing(true);
              }}
            >
              {t('progress.reduce')}
            </button>
          )}
          <button
            type="button"
            onClick={() => {
              if (window.confirm(t('progress.withdrawConfirm'))) void act(() => progressApi.withdraw(listingId));
            }}
          >
            {t('progress.withdraw')}
          </button>
        </>
      )}
    </section>
  );
}
