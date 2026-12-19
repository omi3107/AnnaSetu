import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { MealServiceToday } from './siteApi';

interface Props {
  row: MealServiceToday;
  online: boolean;
  onSave(headcount: number): Promise<void>;
}

const STEP = 5;
const MAX = 5000;

/** One Meal Service: Headcount stepper, received, Need (site-ops spec "Site home"). */
export function HeadcountRow({ row, online, onSave }: Props) {
  const { t } = useTranslation();
  const [value, setValue] = useState<number>(row.headcount ?? row.yesterdayHeadcount ?? 0);
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState(false);
  const missing = row.headcount === null;
  const changed = value !== row.headcount;

  const save = async (n: number) => {
    setValue(n);
    setSaving(true);
    setFailed(false);
    try {
      await onSave(n);
    } catch {
      setFailed(true); // value kept for Retry
    } finally {
      setSaving(false);
    }
  };
  const clamp = (n: number) => Math.max(0, Math.min(MAX, n));

  return (
    <li className={`so-card${row.current ? ' so-card--current' : ''}`}>
      <h3>
        {row.name} <span className="so-muted">{row.start}–{row.end}</span>
        {row.current && <span className="so-badge">{t(row.inProgress ? 'site.now' : 'site.next')}</span>}
      </h3>
      {missing && <p className="so-prompt">{t('site.enterHeadcount', { name: row.name })}</p>}
      <dl className="so-numbers">
        <div>
          <dt>{t('site.headcount')}</dt>
          <dd>{row.headcount ?? '—'}</dd>
        </div>
        <div>
          <dt>{t('site.received')}</dt>
          <dd>{row.platesReceived}</dd>
        </div>
        <div>
          <dt>{t('site.need')}</dt>
          <dd>{row.need}</dd>
        </div>
      </dl>
      {row.estimated && <p className="so-badge so-badge--estimated">{t('site.estimated')}</p>}
      <div className="so-stepper" aria-busy={saving}>
        <button
          type="button"
          aria-label={t('site.less')}
          disabled={!online || saving}
          onClick={() => setValue((v) => clamp(v - STEP))}
        >
          −
        </button>
        <input
          type="number"
          inputMode="numeric"
          min={0}
          max={MAX}
          aria-label={t('site.headcountFor', { name: row.name })}
          value={value}
          disabled={!online || saving}
          onChange={(e) => setValue(clamp(Number(e.target.value) || 0))}
        />
        <button
          type="button"
          aria-label={t('site.more')}
          disabled={!online || saving}
          onClick={() => setValue((v) => clamp(v + STEP))}
        >
          +
        </button>
        <button type="button" disabled={!online || saving || !changed} onClick={() => void save(value)}>
          {saving ? t('site.saving') : t('site.save')}
        </button>
      </div>
      {missing && row.yesterdayHeadcount !== null && (
        <button type="button" disabled={!online || saving} onClick={() => void save(row.yesterdayHeadcount ?? 0)}>
          {t('site.sameAsYesterday', { n: row.yesterdayHeadcount })}
        </button>
      )}
      {failed && (
        <p role="alert">
          {t('site.saveFailed')}{' '}
          <button type="button" onClick={() => void save(value)}>
            {t('foodSafety.retry')}
          </button>
        </p>
      )}
    </li>
  );
}
