import { useTranslation } from 'react-i18next';
import { type Period, PERIODS } from './impactApi';

export function PeriodChips({ period, onChange }: { period: Period; onChange: (p: Period) => void }) {
  const { t } = useTranslation();
  return (
    <div className="im-chips" role="group" aria-label={t('impact.periodLabel')}>
      {PERIODS.map((p) => (
        <button key={p} type="button" aria-pressed={p === period} onClick={() => onChange(p)}>
          {t(`impact.period.${p}`)}
        </button>
      ))}
    </div>
  );
}
