import { useCallback, useContext, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { realtime, type RealtimeClient, useLiveResource } from '../../lib/realtime';
import { useAuth } from '../accounts-roles';
import { DecisionSheet, SpoilageClock, VerdictCard, type DecisionBody } from '../food-safety';
import { formatTime } from '../food-safety/format';
import { ReplyCountdown } from './ReplyCountdown';
import { type Offer, OffersApiContext } from './offersApi';
import './offers.css';
import { PushPrompt } from '../notifications/PushPrompt';

type Outcome = { kind: 'accepted' | 'rejected' | 'gone'; plates?: number } | null;

/** Site In-charge: pending Offers, detail and Decision (spec: docs/specs/matching-offers.md). */
export function OfferInboxPage({ client = realtime }: { client?: RealtimeClient }) {
  const { t } = useTranslation();
  const { activeRole } = useAuth();
  const offersApi = useContext(OffersApiContext);
  const siteId = activeRole?.role === 'SITE_INCHARGE' ? activeRole.scopeId : null;
  const [openId, setOpenId] = useState<string | null>(null);
  const [outcome, setOutcome] = useState<Outcome>(null);

  // A new Offer arrives as a notification on the user's inbox socket: refetch then;
  // polled every 5 s while the socket is down (D64).
  const loadOffers = useCallback(() => offersApi.list(siteId ?? ''), [offersApi, siteId]);
  const live = useLiveResource<Offer[]>(siteId ? { inbox: true } : null, loadOffers, { client });
  const offers = live.data ?? [];
  const load = live.data !== undefined ? 'ready' : live.error !== undefined ? 'error' : 'loading';
  const refresh = live.refresh;

  if (!siteId) {
    return (
      <section className="mo-page">
        <h1>{t('pages.offers.title')}</h1>
        <p>{t('offers.needSiteRole')}</p>
      </section>
    );
  }
  if (load === 'loading') return <p className="mo-page" aria-busy="true">{t('offers.loading')}</p>;
  if (load === 'error') {
    return (
      <section className="mo-page" role="alert">
        <p>{t('offers.failed')}</p>
        <button type="button" onClick={() => void refresh()}>
          {t('foodSafety.retry')}
        </button>
      </section>
    );
  }

  const open = offers.find((o) => o.shareId === openId);
  if (outcome) {
    return (
      <section className="mo-page" role="status">
        <p>{t(`offers.outcome.${outcome.kind}`, { plates: outcome.plates })}</p>
        <button
          type="button"
          onClick={() => {
            setOutcome(null);
            setOpenId(null);
          }}
        >
          {t('offers.back')}
        </button>
      </section>
    );
  }
  if (openId && !open) {
    return (
      <section className="mo-page" role="status">
        <p>{t('offers.outcome.gone')}</p>
        <button type="button" onClick={() => setOpenId(null)}>
          {t('offers.back')}
        </button>
      </section>
    );
  }
  if (open) {
    return (
      <OfferDetail
        offer={open}
        onBack={() => setOpenId(null)}
        onDone={(o) => {
          setOutcome(o);
          void refresh();
        }}
        onRefresh={() => void refresh()}
      />
    );
  }
  return (
    <section className="mo-page">
      <h1>{t('pages.offers.title')}</h1>
      <PushPrompt />
      {offers.length === 0 ? (
        <p>{t('offers.empty')}</p>
      ) : (
        <ul className="mo-list">
          {offers.map((o) => (
            <li key={o.shareId}>
              <OfferCard offer={o} onOpen={() => setOpenId(o.shareId)} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function dishNames(o: Offer): string {
  return o.dishes.map((d) => d.name ?? d.dishId).join(', ');
}

function OfferCard({ offer, onOpen }: { offer: Offer; onOpen: () => void }) {
  const { t } = useTranslation();
  return (
    <article className={`mo-card${offer.caution ? ' mo-card--caution' : ''}`}>
      <h2>
        {offer.isTopUp ? t('offers.topUp', { plates: offer.platesOffered }) : t('offers.plates', { count: offer.platesOffered })}
      </h2>
      <p>{dishNames(offer)}</p>
      <p>
        <span className={`fs-badge fs-badge--${offer.verdict.toLowerCase()}`}>{t(`foodSafety.verdict.${offer.verdict}`)}</span>
      </p>
      <SpoilageClock safeUntil={offer.safeUntil} startedAt={offer.offeredAt} />
      <ReplyCountdown offeredAt={offer.offeredAt} replyBy={offer.replyBy} />
      <button type="button" className="primary" onClick={onOpen}>
        {t('offers.open')}
      </button>
    </article>
  );
}

interface DetailProps {
  offer: Offer;
  onBack: () => void;
  onDone: (o: NonNullable<Outcome>) => void;
  onRefresh: () => void;
}

function OfferDetail({ offer, onBack, onDone, onRefresh }: DetailProps) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage ?? 'en';
  const offersApi = useContext(OffersApiContext);
  const [plates, setPlates] = useState(offer.platesOffered);
  const valid = Number.isInteger(plates) && plates >= 1 && plates <= offer.platesOffered;
  const m = offer.matchReason;

  async function decide(body: DecisionBody) {
    if (body.decision === 'REJECT') {
      await offersApi.reject(offer.shareId, body.reason ?? '');
      onDone({ kind: 'rejected' });
      return;
    }
    await offersApi.accept(offer.shareId, {
      ...body,
      ...(plates < offer.platesOffered ? { plates } : {}),
    });
    onDone({ kind: 'accepted', plates });
  }

  return (
    <section className="mo-page">
      <button type="button" onClick={onBack}>
        {t('offers.back')}
      </button>
      <h1>{t('offers.plates', { count: offer.platesOffered })}</h1>
      <ul>
        {offer.dishes.map((d) => (
          <li key={d.dishId}>
            {d.name ?? d.dishId} · {Math.round(d.ratio * 100)}%{d.indivisible ? ` · ${t('offers.indivisible')}` : ''}
          </li>
        ))}
      </ul>
      <VerdictCard
        status="ready"
        assessment={{
          verdict: offer.verdict,
          reasons: offer.reasons,
          safeUntil: offer.safeUntil,
          expired: offer.expired,
          setBy: '',
          rulesVersion: '',
        }}
      />
      <SpoilageClock safeUntil={offer.safeUntil} startedAt={offer.offeredAt} />
      <ReplyCountdown offeredAt={offer.offeredAt} replyBy={offer.replyBy} />
      <p>{t('offers.arrival', { time: formatTime(offer.expectedArrival, lang) })}</p>
      <p>
        {t('offers.matchReason', {
          km: m.distanceKm,
          need: m.need,
          margin: Math.floor(m.marginMin / 60) > 0 ? `${Math.floor(m.marginMin / 60)} h` : `${m.marginMin} min`,
        })}
      </p>
      {offer.reasonCodes.includes('NEED_ESTIMATED') && <p>{t('offers.estimated')}</p>}
      {offer.caution && (
        <p role="note" className="mo-caution">
          {offer.reasonCodes.includes('CAUTION_OUTSIDE_MEAL_TIMES') ? t('offers.cautionMealTimes') : t('offers.cautionLate')}
        </p>
      )}
      {offer.pickupArea && <p>{t('offers.pickupArea', { area: offer.pickupArea })}</p>}
      <label>
        {t('offers.platesToAccept')}
        <input
          type="number"
          min={1}
          max={offer.platesOffered}
          value={Number.isNaN(plates) ? '' : plates}
          onChange={(e) => setPlates(e.target.valueAsNumber)}
        />
      </label>
      {!valid && <p role="alert">{t('offers.platesRange', { max: offer.platesOffered })}</p>}
      {valid && (
        <DecisionSheet verdict={offer.verdict} expired={offer.expired} onDecide={decide} onRefresh={onRefresh} />
      )}
    </section>
  );
}
