import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';

/** Reply Window countdown; highlighted after half the window (the reminder point, D87). */
export function ReplyCountdown({ offeredAt, replyBy }: { offeredAt: string; replyBy: string }) {
  const { t } = useTranslation();
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  const start = Date.parse(offeredAt);
  const end = Date.parse(replyBy);
  const left = Math.max(0, end - now);
  if (left === 0) return <p className="mo-reply mo-reply--over">{t('offers.replyOver')}</p>;
  const reminder = now >= start + (end - start) / 2;
  const mm = Math.floor(left / 60_000);
  const ss = String(Math.floor((left % 60_000) / 1000)).padStart(2, '0');
  return (
    <p className={`mo-reply${reminder ? ' mo-reply--reminder' : ''}`} role="timer">
      {t(reminder ? 'offers.replySoon' : 'offers.replyIn', { time: `${mm}:${ss}` })}
    </p>
  );
}
