import { useTranslation } from 'react-i18next';
import { formatDateTime } from './format';
import type { FssaiLabelData } from './types';
import './foodSafety.css';

export interface FssaiLabelProps {
  status: 'ready' | 'error';
  label?: FssaiLabelData;
  onRetry?: () => void;
}

/** FSSAI Label (Surplus Food Regs 6(3), Sch-I 2(1)): view and print at A6 / receipt width. */
export function FssaiLabel({ status, label, onRetry }: FssaiLabelProps) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage ?? 'en';

  if (status === 'error' || !label) {
    return (
      <section className="fs-card" role="alert">
        <p>{t('foodSafety.label.error')}</p>
        {onRetry && (
          <button type="button" onClick={onRetry}>
            {t('foodSafety.retry')}
          </button>
        )}
      </section>
    );
  }

  const prepared = formatDateTime(label.preparedAt, lang);
  const source = [label.source.name, label.source.area].filter(Boolean).join(', ');
  return (
    <article className="fs-label" aria-label={t('foodSafety.label.title')}>
      <h2>{t('foodSafety.label.title')}</h2>
      {label.updatedAfterPickup && <p className="fs-banner fs-banner--caution">{t('foodSafety.label.updated')}</p>}
      <dl>
        <dt>{t('foodSafety.label.foods')}</dt>
        <dd>
          <ul>
            {label.foods.map((f, i) => (
              <li key={`${f.name}-${i}`}>
                {f.name}
                {f.diet && <> · {t(`foodSafety.label.diet.${f.diet as 'VEG' | 'NON_VEG' | 'JAIN'}`)}</>}
                {' · '}
                {t('foodSafety.label.allergens')}: {f.allergens.length ? f.allergens.join(', ') : t('foodSafety.label.none')}
              </li>
            ))}
          </ul>
        </dd>
        <dt>{t('foodSafety.label.source')}</dt>
        <dd>{source || t('foodSafety.label.none')}</dd>
        <dt>{t('foodSafety.label.prepared')}</dt>
        <dd>{label.preparedAtAssumed ? t('foodSafety.label.preparedAssumed', { time: prepared }) : prepared}</dd>
        <dt>{t('foodSafety.label.lastConsumption')}</dt>
        <dd>{formatDateTime(label.lastConsumptionAt, lang)}</dd>
        <dt>{t('foodSafety.label.ref')}</dt>
        <dd>{label.listingRef}</dd>
      </dl>
      <button type="button" className="fs-no-print" onClick={() => window.print()}>
        {t('foodSafety.label.print')}
      </button>
    </article>
  );
}
