import { useContext, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ApiError } from '../../lib/api';
import { DonorApiContext, type Place } from '../accounts-roles';
import { PinMap } from '../accounts-roles/PinMap';
import { type Diet, type MealServiceDef, SiteApiContext, type SiteSettings, type SiteView } from './siteApi';
import { useOnline } from './SiteHome';
import './siteOps.css';

const DIETS: Diet[] = ['VEG', 'NON_VEG', 'JAIN'];

const minutes = (hhmm: string) => {
  const [h = 0, m = 0] = hhmm.split(':').map(Number);
  return h * 60 + m;
};

/** Client-side mirror of the server rule (D101): no empty windows, no overlaps. */
export function mealServicesProblem(rows: MealServiceDef[]): 'EMPTY' | 'OVERLAP' | 'NAME' | null {
  const spans: [number, number][] = [];
  for (const r of rows) {
    if (!r.name.trim()) return 'NAME';
    if (!/^\d\d:\d\d$/.test(r.start) || !/^\d\d:\d\d$/.test(r.end) || r.start === r.end) return 'EMPTY';
    const s = minutes(r.start);
    const e = minutes(r.end) + (r.end <= r.start ? 1440 : 0);
    spans.push([s, e]);
  }
  for (const [i, [aStart, aEnd]] of spans.entries()) {
    for (const [bStart, bEnd] of spans.slice(i + 1)) {
      for (const shift of [-1440, 0, 1440]) {
        if (aStart < bEnd + shift && bStart + shift < aEnd) return 'OVERLAP';
      }
    }
  }
  return null;
}

interface Props {
  siteId: string;
  /** Org Admin edits all fields; Site In-charge only storage Plates (D27, D92). */
  isOrgAdmin: boolean;
}

/** Site settings (spec "Site settings"). */
export function SiteSettingsForm({ siteId, isOrgAdmin }: Props) {
  const { t } = useTranslation();
  const siteApi = useContext(SiteApiContext);
  const places = useContext(DonorApiContext); // signed-in place search (D97)
  const online = useOnline();
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<Place[] | null>(null);
  const [location, setLocation] = useState<{ lat: number; lng: number } | null>(null);
  const [site, setSite] = useState<SiteView | null>(null);
  const [failed, setFailed] = useState(false);
  const [form, setForm] = useState<Required<Omit<SiteSettings, 'location'>> | null>(null);
  const [status, setStatus] = useState<'idle' | 'saving' | 'saved' | 'error' | 'invalid'>('idle');

  useEffect(() => {
    let alive = true;
    siteApi.get(siteId).then(
      (s) => {
        if (!alive) return;
        setSite(s);
        setForm({
          storagePlates: s.storagePlates,
          mealServices: s.mealServices.map((m) => ({ ...m })),
          diets: [...s.diets],
          canReheat: s.canReheat,
          sensitive: s.sensitive,
          exactAddress: s.exactAddress ?? '',
        });
      },
      () => alive && setFailed(true),
    );
    return () => {
      alive = false;
    };
  }, [siteApi, siteId]);

  if (failed) return <p role="alert" className="so-page">{t('site.failed')}</p>;
  if (!site || !form) return <p className="so-page" aria-busy="true">{t('site.loading')}</p>;

  const problem = isOrgAdmin ? mealServicesProblem(form.mealServices) : null;
  const set = (patch: Partial<typeof form>) => setForm({ ...form, ...patch });
  const setRow = (i: number, patch: Partial<MealServiceDef>) =>
    set({ mealServices: form.mealServices.map((r, j) => (j === i ? { ...r, ...patch } : r)) });

  const save = async () => {
    const body: SiteSettings = isOrgAdmin
      ? { ...form, exactAddress: form.exactAddress.trim() || undefined }
      : { storagePlates: form.storagePlates };
    if (!body.exactAddress) delete body.exactAddress;
    if (isOrgAdmin && location) body.location = location;
    setStatus('saving');
    try {
      setSite(await siteApi.update(siteId, body));
      setStatus('saved');
    } catch (e) {
      setStatus(e instanceof ApiError && e.code === 'VALIDATION_FAILED' ? 'invalid' : 'error');
    }
  };

  return (
    <section className="so-page">
      <h1>{t('site.settings')}</h1>
      <label>
        {t('site.storagePlates')}
        <input
          type="number"
          min={0}
          max={5000}
          value={form.storagePlates}
          onChange={(e) => set({ storagePlates: Math.max(0, Number(e.target.value) || 0) })}
        />
      </label>
      {isOrgAdmin ? (
        <>
          <fieldset>
            <legend>{t('site.mealServices')}</legend>
            {form.mealServices.map((r, i) => (
              <div className="so-row" key={r.mealServiceId ?? `new-${i}`}>
                <input
                  aria-label={t('site.mealName')}
                  value={r.name}
                  maxLength={40}
                  onChange={(e) => setRow(i, { name: e.target.value })}
                />
                <input
                  type="time"
                  aria-label={t('site.start')}
                  value={r.start}
                  onChange={(e) => setRow(i, { start: e.target.value })}
                />
                <input
                  type="time"
                  aria-label={t('site.end')}
                  value={r.end}
                  onChange={(e) => setRow(i, { end: e.target.value })}
                />
                <button
                  type="button"
                  onClick={() => set({ mealServices: form.mealServices.filter((_, j) => j !== i) })}
                >
                  {t('site.remove')}
                </button>
              </div>
            ))}
            <button
              type="button"
              onClick={() => set({ mealServices: [...form.mealServices, { name: '', start: '12:00', end: '15:00' }] })}
            >
              {t('site.addMealService')}
            </button>
            {problem && <p role="alert">{t(`site.mealProblem.${problem}`)}</p>}
          </fieldset>
          <fieldset>
            <legend>{t('site.diets')}</legend>
            {DIETS.map((d) => (
              <label key={d}>
                <input
                  type="checkbox"
                  checked={form.diets.includes(d)}
                  onChange={(e) =>
                    set({ diets: e.target.checked ? [...form.diets, d] : form.diets.filter((x) => x !== d) })
                  }
                />
                {t(`site.diet.${d}`)}
              </label>
            ))}
          </fieldset>
          <label>
            <input type="checkbox" checked={form.canReheat} onChange={(e) => set({ canReheat: e.target.checked })} />
            {t('site.canReheat')}
          </label>
          <label>
            <input type="checkbox" checked={form.sensitive} onChange={(e) => set({ sensitive: e.target.checked })} />
            {t('site.sensitive')}
          </label>
          <label>
            {t('site.address')}
            <input value={form.exactAddress} maxLength={300} onChange={(e) => set({ exactAddress: e.target.value })} />
          </label>
          <div className="so-row">
            <input aria-label={t('site.searchAddress')} value={query} onChange={(e) => setQuery(e.target.value)} />
            <button
              type="button"
              disabled={!online || query.trim().length < 2}
              onClick={() => places.searchPlaces(query.trim()).then(setResults, () => setResults([]))}
            >
              {t('site.search')}
            </button>
          </div>
          {results?.length === 0 && <p>{t('site.noResults')}</p>}
          {results && results.length > 0 && (
            <ul className="so-list">
              {results.map((r) => (
                <li key={`${r.lat},${r.lng}`}>
                  <button
                    type="button"
                    onClick={() => {
                      set({ exactAddress: r.text });
                      setLocation({ lat: r.lat, lng: r.lng });
                      setResults(null);
                    }}
                  >
                    {r.text}
                  </button>
                </li>
              ))}
            </ul>
          )}
          {location && <PinMap lat={location.lat} lng={location.lng} onMove={(lat, lng) => setLocation({ lat, lng })} />}
        </>
      ) : (
        <dl className="so-readonly">
          <dt>{t('site.mealServices')}</dt>
          <dd>{site.mealServices.map((m) => `${m.name} ${m.start}–${m.end}`).join(', ') || '—'}</dd>
          <dt>{t('site.diets')}</dt>
          <dd>{site.diets.map((d) => t(`site.diet.${d}`)).join(', ')}</dd>
          <dt>{t('site.canReheat')}</dt>
          <dd>{t(site.canReheat ? 'site.yes' : 'site.no')}</dd>
          <dt>{t('site.sensitive')}</dt>
          <dd>{t(site.sensitive ? 'site.yes' : 'site.no')}</dd>
          <dt>{t('site.address')}</dt>
          <dd>{site.exactAddress ?? '—'}</dd>
          <dd className="so-muted">{t('site.askOrgAdmin')}</dd>
        </dl>
      )}
      <button
        type="button"
        disabled={!online || status === 'saving' || problem !== null || (isOrgAdmin && form.diets.length === 0)}
        onClick={() => void save()}
      >
        {status === 'saving' ? t('site.saving') : t('site.save')}
      </button>
      {status === 'saved' && <p role="status">{t('site.saved')}</p>}
      {status === 'invalid' && <p role="alert">{t('site.invalid')}</p>}
      {status === 'error' && <p role="alert">{t('site.saveFailed')}</p>}
      {!online && <p role="status">{t('site.offline')}</p>}
    </section>
  );
}
