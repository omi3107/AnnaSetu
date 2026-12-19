import { Clock, CheckCircle2 } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { useSpoilageClock } from '../../hooks';
import '../ui/ui.css';

export function SpoilageClock({
  safeUntil,
  assessedAt,
  deliveredAt,
}: {
  safeUntil?: string;
  assessedAt?: string;
  deliveredAt?: string;
}) {
  const { t } = useTranslation();
  const clock = useSpoilageClock(safeUntil, assessedAt, deliveredAt);

  if (deliveredAt) {
    return (
      <span className="as-clock as-clock--normal">
        <CheckCircle2 size={14} aria-hidden="true" />
        <span>{t('safety.clock.stopped')}</span>
      </span>
    );
  }

  return (
    <span className={`as-clock as-clock--${clock.urgency}`}>
      <Clock size={14} aria-hidden="true" />
      <span>
        {clock.isExpired
          ? t('safety.clock.expiredAgo', { duration: clock.formatted })
          : t('safety.clock.timeLeft', { duration: clock.formatted })}
      </span>
    </span>
  );
}
