import { type ReactNode, useCallback, useContext } from 'react';
import { useTranslation } from 'react-i18next';
import { ImpactApiContext, type Period, type ViewName, type ViewResponses } from './impactApi';
import { usePolled } from './usePolled';

interface Props<V extends ViewName> {
  name: V;
  period: Period;
  title: string;
  means: string;
  isEmpty: (data: ViewResponses[V]) => boolean;
  empty: string;
  children: (data: ViewResponses[V], refresh: () => Promise<void>) => ReactNode;
  wide?: boolean;
}

/** One dashboard view with its loading / empty / error states and "what this means" (D52). */
export function ViewSection<V extends ViewName>({ name, period, title, means, isEmpty, empty, children, wide }: Props<V>) {
  const { t } = useTranslation();
  const impactApi = useContext(ImpactApiContext);
  const load = useCallback(() => impactApi.view(name, period), [impactApi, name, period]);
  const view = usePolled(load);
  const id = `im-${name}`;
  return (
    <section className={`im-section${wide ? ' im-wide' : ''}`} aria-labelledby={id}>
      <h2 id={id}>{title}</h2>
      <p className="im-means">{means}</p>
      {view.data ? (
        isEmpty(view.data) ? <p>{empty}</p> : children(view.data, view.refresh)
      ) : view.error !== undefined ? (
        <div role="alert" className="im-error">
          <p>{t('impact.viewFailed')}</p>
          <button type="button" onClick={() => void view.refresh()}>
            {t('foodSafety.retry')}
          </button>
        </div>
      ) : (
        <div className="im-skeleton im-skeleton--block" aria-busy="true" aria-label={t('impact.viewLoading')} />
      )}
    </section>
  );
}
