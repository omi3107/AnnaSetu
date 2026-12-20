import { useTranslation } from 'react-i18next';
import { formatReason, formatTime } from './format';
import type { Assessment } from './types';
import './foodSafety.css';

const ICON = { SAFE: '✓', CAUTION: '!', UNSAFE: '✕' } as const;

export interface VerdictCardProps {
  status: 'loading' | 'ready' | 'error';
  assessment?: Assessment;
  onRetry?: () => void;
  /** Set after a Reassessment moved Safe-until earlier. */
  shortened?: { from: string; to: string };
}

/** Verdict, Reasons and Safe-until (draft review, Offer, Job, delivery). Never blocks anything (D6). */
export function VerdictCard({ status, assessment, onRetry, shortened }: VerdictCardProps) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage ?? 'en';

  if (status === 'loading') {
    return (
      <section className="fs-card" aria-busy="true" aria-label={t('foodSafety.verdict.loading')}>
        <div className="fs-skeleton" />
        <div className="fs-skeleton fs-skeleton--short" />
      </section>
    );
  }
  if (status === 'error' || !assessment) {
    return (
      <section className="fs-card" role="alert">
        <p>{t('foodSafety.verdict.failed')}</p>
        {onRetry && (
          <button type="button" onClick={onRetry}>
            {t('foodSafety.retry')}
          </button>
        )}
      </section>
    );
  }

  const { verdict } = assessment;
  const reasons = assessment.reasons.filter((r) => r.code !== 'SET_BY');
  return (
    <section className={`fs-card fs-card--${verdict.toLowerCase()}`} aria-label={t('foodSafety.verdict.title')}>
      {assessment.expired && (
        <p className="fs-banner fs-banner--unsafe" role="alert">
          {t('foodSafety.verdict.expiredBanner')}
        </p>
      )}
      {shortened && (
        <p className="fs-banner fs-banner--caution" role="status">
          {t('foodSafety.verdict.shortened', {
            from: formatTime(shortened.from, lang),
            to: formatTime(shortened.to, lang),
          })}
        </p>
      )}
      <p className={`fs-badge fs-badge--${verdict.toLowerCase()}`}>
        <span aria-hidden="true">{ICON[verdict]}</span> {t(`foodSafety.verdict.${verdict}`)}
      </p>
      <p>{t('foodSafety.verdict.safeUntil', { time: formatTime(assessment.safeUntil, lang) })}</p>
      {assessment.setBy && <p className="fs-muted">{t('foodSafety.verdict.setBy', { dish: assessment.setBy })}</p>}
      {reasons.length > 0 && (
        <ul className="fs-reasons" aria-label={t('foodSafety.verdict.reasons')}>
          {reasons.map((r, i) => (
            <li key={`${r.code}-${i}`}>{formatReason(t, r, lang)}</li>
          ))}
        </ul>
      )}
    </section>
  );
}
