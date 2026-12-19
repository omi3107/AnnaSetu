import { useCallback, useContext } from 'react';
import { useTranslation } from 'react-i18next';
import { ImpactApiContext, type Period } from './impactApi';
import { usePolled } from './usePolled';

const VERDICTS = ['safe', 'caution', 'unsafe'] as const;
const COLOR = { safe: 'var(--as-color-verdict-safe)', caution: 'var(--as-color-verdict-caution)', unsafe: 'var(--as-color-verdict-unsafe)' };

/** Internal safety numbers for the Platform Admin only (D51). Each chart is also a table. */
export function SafetyMetrics({ period }: { period: Period }) {
  const { t } = useTranslation();
  const impactApi = useContext(ImpactApiContext);
  const load = useCallback(() => impactApi.safetyMetrics(period), [impactApi, period]);
  const m = usePolled(load);
  const d = m.data;
  return (
    <section className="im-section" aria-labelledby="im-safety">
      <h2 id="im-safety">{t('impact.safety.title')}</h2>
      <p className="im-means">{t('impact.safety.means')}</p>
      {!d ? (
        m.error !== undefined ? (
          <div role="alert" className="im-error">
            <p>{t('impact.viewFailed')}</p>
            <button type="button" onClick={() => void m.refresh()}>
              {t('foodSafety.retry')}
            </button>
          </div>
        ) : (
          <div className="im-skeleton im-skeleton--block" aria-busy="true" aria-label={t('impact.viewLoading')} />
        )
      ) : (
        <>
          <h3>{t('impact.safety.verdicts')}</h3>
          <VerdictMix counts={d.verdictCounts} />
          <dl className="so-numbers">
            <div>
              <dt>{t('impact.safety.unsafeAccepted')}</dt>
              <dd>{d.unsafeAccepted}</dd>
            </div>
            <div>
              <dt>{t('impact.safety.notRecorded')}</dt>
              <dd>{d.outcomeNotRecorded}</dd>
            </div>
          </dl>
          <h3>{t('impact.safety.rejections')}</h3>
          {d.rejections.length === 0 ? (
            <p>{t('impact.safety.none')}</p>
          ) : (
            <table className="so-table">
              <thead>
                <tr>
                  <th scope="col">{t('impact.safety.step')}</th>
                  <th scope="col">{t('impact.safety.reason')}</th>
                  <th scope="col">{t('impact.safety.count')}</th>
                </tr>
              </thead>
              <tbody>
                {d.rejections.map((r) => (
                  <tr key={`${r.step}|${r.reason}`}>
                    <td>{t(`impact.safety.steps.${r.step}`, { defaultValue: r.step })}</td>
                    <td>{r.reason}</td>
                    <td>{r.count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <h3>{t('impact.safety.discards')}</h3>
          {d.discards.length === 0 ? (
            <p>{t('impact.safety.none')}</p>
          ) : (
            <table className="so-table">
              <tbody>
                {d.discards.map((r) => (
                  <tr key={r.reason}>
                    <th scope="row">{r.reason}</th>
                    <td>{r.count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}
    </section>
  );
}

/** Verdict mix at listing as one segmented bar with a labelled legend (never colour alone). */
function VerdictMix({ counts }: { counts: Record<(typeof VERDICTS)[number], number> }) {
  const { t } = useTranslation();
  const total = VERDICTS.reduce((s, v) => s + counts[v], 0);
  return (
    <>
      <div className="im-mix" aria-hidden="true">
        {total > 0 &&
          VERDICTS.filter((v) => counts[v] > 0).map((v) => (
            <span key={v} style={{ flexGrow: counts[v], background: COLOR[v] }} title={`${t(`impact.safety.verdict.${v}`)}: ${counts[v]}`} />
          ))}
      </div>
      <ul className="im-mix-legend">
        {VERDICTS.map((v) => (
          <li key={v}>
            <span className="im-cell" style={{ background: COLOR[v] }} aria-hidden="true" /> {t(`impact.safety.verdict.${v}`)}: {counts[v]}
          </li>
        ))}
      </ul>
    </>
  );
}
