import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatTime } from './format';
import './foodSafety.css';

export interface SpoilageClockProps {
  safeUntil: string;
  /** When the clock started (Listing confirm); 50 % is measured from here. */
  startedAt: string;
  /** Server time − device time, from the last sync (no per-second polling). */
  serverOffsetMs?: number;
  /** Set at Delivery: the clock stops. */
  deliveredAt?: string;
  lastSyncedAt?: string;
  online?: boolean;
}

const MINUTE = 60_000;
const RED_MINUTES = 15;

type Tone = 'normal' | 'amber' | 'red' | 'expired' | 'stopped';

/** Countdown to Safe-until on every screen that shows the food (D85). Counts on the device, also offline. */
export function SpoilageClock({
  safeUntil,
  startedAt,
  serverOffsetMs = 0,
  deliveredAt,
  lastSyncedAt,
  online,
}: SpoilageClockProps) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage ?? 'en';
  const [now, setNow] = useState(() => Date.now() + serverOffsetMs);

  useEffect(() => {
    if (deliveredAt) return undefined;
    setNow(Date.now() + serverOffsetMs);
    const id = setInterval(() => setNow(Date.now() + serverOffsetMs), 1000);
    return () => clearInterval(id);
  }, [serverOffsetMs, deliveredAt]);

  const end = Date.parse(safeUntil);
  const total = Math.max(end - Date.parse(startedAt), 0);
  const left = end - now;
  const isOnline = online ?? (typeof navigator === 'undefined' ? true : navigator.onLine);

  let tone: Tone;
  let text: string;
  if (deliveredAt) {
    tone = 'stopped';
    text = t('foodSafety.clock.delivered', { time: formatTime(deliveredAt, lang) });
  } else if (left <= 0) {
    tone = 'expired';
    text = t('foodSafety.clock.expired', { minutes: Math.floor(-left / MINUTE) });
  } else {
    const mins = Math.floor(left / MINUTE);
    const hm = `${Math.floor(mins / 60)}:${String(mins % 60).padStart(2, '0')}`;
    text = t('foodSafety.clock.left', { time: hm });
    tone = left <= RED_MINUTES * MINUTE ? 'red' : left <= total / 2 ? 'amber' : 'normal';
  }

  return (
    <div className={`fs-clock fs-clock--${tone}`} role="timer" aria-label={t('foodSafety.clock.label')}>
      <span>{text}</span>
      {tone === 'red' && <span className="fs-clock__hint">{t('foodSafety.clock.soon')}</span>}
      {!isOnline && lastSyncedAt && (
        <small className="fs-muted">{t('foodSafety.clock.lastSynced', { time: formatTime(lastSyncedAt, lang) })}</small>
      )}
    </div>
  );
}
