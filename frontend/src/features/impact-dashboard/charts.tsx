import { useTranslation } from 'react-i18next';
import type { CalendarDay, Funnel, HungerGapRow } from './impactApi';

// Carbon data-vis palette (D112, ADR 0006): blue for the main series, magenta only for "lost"
// (never Verdict colours), sequential blue for magnitude, neutral for zero.
export const SERIES = '#0f62fe';
export const LOST = '#9f1853';
const SEQUENTIAL = ['#a6c8ff', '#78a9ff', '#4589ff', '#0043ce', '#002d9c'];
const ZERO = '#e4eaf2';

const useLang = () => (useTranslation().i18n.resolvedLanguage === 'hi' ? 'hi' : 'en');
const useNum = () => new Intl.NumberFormat(useLang() === 'hi' ? 'hi-IN' : 'en-IN');

function Bar({ pct, color = SERIES }: { pct: number; color?: string }) {
  return (
    <span className="im-bar" aria-hidden="true">
      <span className="im-bar__fill" style={{ width: `${Math.max(0, Math.min(100, pct))}%`, background: color }} />
    </span>
  );
}

/** % of Headcount fed per area and Meal Service (D92). A table: the bars are decoration. */
export function HungerGapChart({ rows }: { rows: HungerGapRow[] }) {
  const { t } = useTranslation();
  const lang = useLang();
  const n = useNum();
  return (
    <table className="im-chart-table">
      <thead>
        <tr>
          <th scope="col">{t('impact.hungerGap.area')}</th>
          <th scope="col">{t('impact.hungerGap.fed')}</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={`${r.areaId}|${r.mealService}`} title={t('impact.hungerGap.detail', { fed: n.format(r.fed), headcount: n.format(r.headcount) })}>
            <th scope="row">
              {r.areaName[lang]} · {r.mealService}
            </th>
            <td>
              <Bar pct={r.pctFed} />
              <span>
                {n.format(r.pctFed)}% · {t('impact.hungerGap.detail', { fed: n.format(r.fed), headcount: n.format(r.headcount) })}
              </span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const STAGES = ['listed', 'delivered', 'served', 'notRecorded', 'discarded'] as const;

/** Food saved vs lost: listed → delivered → served (+ not recorded) → discarded (D53). */
export function FunnelChart({ funnel }: { funnel: Funnel }) {
  const { t } = useTranslation();
  const n = useNum();
  const max = Math.max(1, ...STAGES.map((s) => funnel[s]));
  return (
    <table className="im-chart-table">
      <tbody>
        {STAGES.map((s) => (
          <tr key={s} title={`${t(`impact.funnel.${s}`)}: ${n.format(funnel[s])}`}>
            <th scope="row">{t(`impact.funnel.${s}`)}</th>
            <td>
              <Bar pct={(100 * funnel[s]) / max} color={s === 'discarded' ? LOST : SERIES} />
              <span>{t('impact.plates', { n: n.format(funnel[s]) })}</span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function step(value: number, max: number): string {
  if (value <= 0 || max <= 0) return ZERO;
  return SEQUENTIAL[Math.min(SEQUENTIAL.length - 1, Math.floor(((value - 1) / max) * SEQUENTIAL.length))]!;
}

/** Calendar heatmap of Meals Served per day across winter, with a table alternative. */
export function FestiveCalendar({ days }: { days: CalendarDay[] }) {
  const { t } = useTranslation();
  const lang = useLang();
  const n = useNum();
  const fmt = new Intl.DateTimeFormat(lang === 'hi' ? 'hi-IN' : 'en-IN', { day: 'numeric', month: 'short', timeZone: 'UTC' });
  const max = Math.max(0, ...days.map((d) => d.mealsServed));
  const first = days[0] ? new Date(`${days[0].date}T00:00:00Z`).getUTCDay() : 0;
  const label = (d: CalendarDay) => t('impact.calendar.cell', { date: fmt.format(new Date(`${d.date}T00:00:00Z`)), n: n.format(d.mealsServed) });
  const busy = days.filter((d) => d.mealsServed > 0);
  return (
    <>
      <div className="im-calendar" aria-hidden="true" style={{ gridTemplateRows: 'repeat(7, 1fr)' }}>
        {Array.from({ length: first }, (_, i) => (
          <span key={`pad${i}`} />
        ))}
        {days.map((d) => (
          <span key={d.date} className="im-cell" title={label(d)} style={{ background: step(d.mealsServed, max) }} />
        ))}
      </div>
      <p className="im-legend" aria-hidden="true">
        {t('impact.calendar.less')}
        {[ZERO, ...SEQUENTIAL].map((c) => (
          <span key={c} className="im-cell" style={{ background: c }} />
        ))}
        {t('impact.calendar.more')}
      </p>
      <table className="visually-hidden-table">
        <caption>{t('impact.calendar.title')}</caption>
        <tbody>
          {busy.map((d) => (
            <tr key={d.date}>
              <td>{label(d)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
