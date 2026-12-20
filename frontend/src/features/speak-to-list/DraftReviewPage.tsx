import { useCallback, useContext, useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate, useParams } from 'react-router';
import { ApiError, NotFoundError, ValidationError } from '../../lib/api';
import { DecisionSheet, VerdictCard, type Assessment, type DecisionBody } from '../food-safety';
import { TermsUpdate } from '../accounts-roles';
import { ListingsApiContext } from './listingsApi';
import {
  DIETS,
  FOOD_CATEGORIES,
  HOLDING_STATES,
  MAX_PHOTOS,
  type HoldingState,
  type Dish,
  type DraftPatch,
  type DraftReview,
  type Listing,
  type Problem,
} from './types';
import { ListingTracking } from '../jobs-tracking';
import { MatchingProgress } from '../matching-offers';
import './speakToList.css';

export const AUTOSAVE_MS = 700;

type Load =
  | { kind: 'loading' }
  | { kind: 'expired' }
  | { kind: 'error' }
  | { kind: 'ready' }
  | { kind: 'confirmed'; assessment: Assessment }
  | { kind: 'matching' };
type SaveState = 'saved' | 'saving' | 'error';

/** "YYYY-MM-DDTHH:mm" in local time for <input type="datetime-local">. */
function toLocalInput(iso?: string | null): string {
  if (!iso) return '';
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function fromLocalInput(value: string): string | null {
  return value ? new Date(value).toISOString() : null;
}

function errorsFrom(e: unknown): Problem[] {
  const fields = e instanceof ApiError ? e.details.fields : undefined;
  return Array.isArray(fields) ? (fields as Problem[]) : [];
}

/** Review form, "Fill in myself" path (spec: Review form). Saves as you go; Confirm needs no problems. */
export function DraftReviewPage() {
  const { t } = useTranslation();
  const { listingId = '' } = useParams();
  const navigate = useNavigate();
  const listings = useContext(ListingsApiContext);

  const [load, setLoad] = useState<Load>({ kind: 'loading' });
  const [form, setForm] = useState<Listing | null>(null);
  const [preview, setPreview] = useState<Assessment | null>(null);
  const [problems, setProblems] = useState<Problem[]>([]);
  const [fieldErrors, setFieldErrors] = useState<Problem[]>([]);
  const [saveState, setSaveState] = useState<SaveState>('saved');
  const [deciding, setDeciding] = useState(false);
  const [needTerms, setNeedTerms] = useState(false);
  const [uploading, setUploading] = useState(false);
  const pending = useRef<DraftPatch>({});
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const apply = useCallback((review: DraftReview) => {
    setPreview(review.preview);
    setProblems(review.problems);
  }, []);

  const handleFailure = useCallback((e: unknown) => {
    if (e instanceof NotFoundError && e.code === 'DRAFT_EXPIRED') setLoad({ kind: 'expired' });
    else if (e instanceof ValidationError) setFieldErrors(errorsFrom(e));
    setSaveState('error');
  }, []);

  useEffect(() => {
    let live = true;
    listings.get(listingId).then(
      (review) => {
        if (!live) return;
        if (review.listing.state !== 'DRAFT') {
          setLoad({ kind: 'matching' }); // confirmed: the Donor watches matching progress
          return;
        }
        setForm(review.listing);
        apply(review);
        setLoad({ kind: 'ready' });
      },
      (e: unknown) => {
        if (!live) return;
        setLoad(e instanceof NotFoundError && e.code === 'DRAFT_EXPIRED' ? { kind: 'expired' } : { kind: 'error' });
      },
    );
    return () => {
      live = false;
    };
  }, [listings, listingId, apply]);

  const flush = useCallback(async () => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
    const patch = pending.current;
    if (Object.keys(patch).length === 0) return;
    pending.current = {};
    setSaveState('saving');
    try {
      const review = await listings.patch(listingId, patch);
      apply(review);
      setFieldErrors([]);
      setSaveState(Object.keys(pending.current).length ? 'saving' : 'saved');
    } catch (e) {
      handleFailure(e);
    }
  }, [listings, listingId, apply, handleFailure]);

  useEffect(() => () => void (timer.current && clearTimeout(timer.current)), []);

  /** Update the form now; save after a short pause (fields are sent as `source: DONOR`). */
  function update(patch: DraftPatch, now = false) {
    setForm((f) => (f ? ({ ...f, ...patch } as Listing) : f));
    pending.current = { ...pending.current, ...patch };
    setSaveState('saving');
    if (timer.current) clearTimeout(timer.current);
    if (now) void flush();
    else timer.current = setTimeout(() => void flush(), AUTOSAVE_MS);
  }

  function updateDish(i: number, change: Partial<Dish>) {
    if (!form) return;
    update({ dishes: form.dishes.map((d, j) => (j === i ? { ...d, ...change } : d)) });
  }

  async function addPhotos(files: FileList | null) {
    if (!form || !files) return;
    const room = MAX_PHOTOS - form.photoKeys.length;
    setUploading(true);
    try {
      const keys: string[] = [];
      for (const file of Array.from(files).slice(0, room)) keys.push(await listings.uploadPhoto(listingId, file));
      update({ photoKeys: [...form.photoKeys, ...keys] }, true);
    } catch {
      setSaveState('error');
    } finally {
      setUploading(false);
    }
  }

  async function startAgain() {
    const listing = await listings.create();
    navigate(`/list/${listing.listingId}`);
  }

  async function decide(body: DecisionBody) {
    const done = await listings.confirm(listingId, body);
    const assessment = (done as unknown as { assessment?: Assessment }).assessment;
    setLoad({ kind: 'confirmed', assessment: assessment ?? (preview as Assessment) });
  }

  if (load.kind === 'loading') return <p aria-busy="true">{t('listing.loading')}</p>;
  if (load.kind === 'error') return <p role="alert">{t('listing.loadFailed')}</p>;
  if (load.kind === 'expired') {
    return (
      <section className="stl-page">
        <h1>{t('listing.expired.title')}</h1>
        <p>{t('listing.expired.body')}</p>
        <button type="button" onClick={() => void startAgain()}>
          {t('listing.expired.startAgain')}
        </button>
      </section>
    );
  }
  if (load.kind === 'confirmed') {
    return (
      <section className="stl-page">
        <h1>{t('listing.confirmed.title')}</h1>
        <VerdictCard status="ready" assessment={load.assessment} />
        <p role="status">{t('listing.confirmed.findingSites')}</p>
        <MatchingProgress listingId={listingId} />
        <ListingTracking listingId={listingId} />
      </section>
    );
  }
  if (load.kind === 'matching') {
    return (
      <section className="stl-page">
        <MatchingProgress listingId={listingId} />
        <ListingTracking listingId={listingId} />
      </section>
    );
  }
  if (!form) return null;

  const all = [...fieldErrors, ...problems];
  const errorFor = (prefix: string) => all.filter((p) => p.field === prefix || p.field.startsWith(`${prefix}.`) || p.field.startsWith(`${prefix}[`));
  const showErrors = (prefix: string) =>
    errorFor(prefix).map((p) => (
      <p key={`${p.field}-${p.code}`} className="stl-error">
        {t(`listing.problem.${p.code}`, { defaultValue: t('listing.problem.OTHER') })}
      </p>
    ));
  const flagged = new Set(form?.intake?.flagged ?? []);
  /** AI field under 70 % confidence: shown for the Donor to check (criterion 7). */
  const check = (field: string) =>
    flagged.has(field) && form?.fieldSources?.[field] !== 'DONOR' ? (
      <span className="stl-check-badge">{t('listing.pleaseCheck')}</span>
    ) : null;
  const showExact = (field: string) =>
    all
      .filter((p) => p.field === field)
      .map((p) => (
        <p key={`${p.field}-${p.code}`} className="stl-error">
          {t(`listing.problem.${p.code}`, { defaultValue: t('listing.problem.OTHER') })}
        </p>
      ));
  const needsCaterer = Boolean(form.catererLicence) || errorFor('catererLicence').length > 0;
  const canConfirm = problems.length === 0 && fieldErrors.length === 0 && saveState === 'saved' && !uploading;

  return (
    <section className="stl-page">
      <header className="stl-head">
        <h1>{t('listing.review.title')}</h1>
        <span role="status" className="stl-save">
          {t(`listing.save.${saveState}`)}
        </span>
      </header>

      {preview ? <VerdictCard status="ready" assessment={preview} /> : <p className="stl-hint">{t('listing.previewNeedsDish')}</p>}

      <fieldset>
        <legend>{t('listing.photos.label', { count: form.photoKeys.length, max: MAX_PHOTOS })}</legend>
        <ul className="stl-photos">
          {form.photoKeys.map((key, i) => (
            <li key={key}>
              {t('listing.photos.item', { n: i + 1 })}
              <button type="button" onClick={() => update({ photoKeys: form.photoKeys.filter((k) => k !== key) }, true)}>
                {t('listing.remove')}
              </button>
            </li>
          ))}
        </ul>
        {form.photoKeys.length < MAX_PHOTOS && (
          <label className="stl-button">
            {uploading ? t('listing.photos.uploading') : t('listing.photos.add')}
            <input
              type="file"
              accept="image/*"
              capture="environment"
              multiple
              hidden
              disabled={uploading}
              onChange={(e) => void addPhotos(e.target.files)}
            />
          </label>
        )}
        {showErrors('photos')}
        {showErrors('photoKeys')}
      </fieldset>

      <fieldset>
        <legend>
          {t('listing.dishes.label')} {check('dishes')}
        </legend>
        {form.dishes.map((dish, i) => (
          <div key={dish.dishId ?? `new-${i}`} className="stl-dish">
            <label>
              {t('listing.dishes.name')}
              <input value={dish.name} maxLength={80} onChange={(e) => updateDish(i, { name: e.target.value })} />
            </label>
            <label>
              {t('listing.dishes.category')}
              <select
                value={dish.foodCategories[0] ?? ''}
                onChange={(e) => updateDish(i, { foodCategories: e.target.value ? [e.target.value] : [] })}
              >
                <option value="">{t('listing.notSet')}</option>
                {FOOD_CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {t(`listing.category.${c}`)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t('listing.dishes.diet')}
              <select value={dish.diet ?? ''} onChange={(e) => updateDish(i, { diet: (e.target.value || null) as Dish['diet'] })}>
                <option value="">{t('listing.notSet')}</option>
                {DIETS.map((d) => (
                  <option key={d} value={d}>
                    {t(`listing.diet.${d}`)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t('listing.dishes.holding')}
              <select
                value={dish.holdingState ?? ''}
                onChange={(e) => updateDish(i, { holdingState: (e.target.value || null) as Dish['holdingState'] })}
              >
                <option value="">{t('listing.dishes.holdingDefault')}</option>
                {HOLDING_STATES.map((h) => (
                  <option key={h} value={h}>
                    {t(`listing.holding.${h}`)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t('listing.dishes.allergens')}
              <input
                value={dish.allergens.join(', ')}
                onChange={(e) =>
                  updateDish(i, {
                    allergens: e.target.value
                      .split(',')
                      .map((a) => a.trim())
                      .filter(Boolean),
                  })
                }
              />
            </label>
            <label className="switch-row stl-keep">
              <span>
                {t('listing.dishes.indivisible')}
                <small>{t('listing.dishes.indivisibleHint')}</small>
              </span>
              <input type="checkbox" role="switch" checked={dish.indivisible} onChange={(e) => updateDish(i, { indivisible: e.target.checked })} />
            </label>
            <button type="button" onClick={() => update({ dishes: form.dishes.filter((_, j) => j !== i) }, true)}>
              {t('listing.dishes.remove', { name: dish.name || t('listing.dishes.unnamed') })}
            </button>
            {showErrors(`dishes[${i}]`)}
          </div>
        ))}
        <button
          type="button"
          onClick={() => update({ dishes: [...form.dishes, { name: '', foodCategories: [], allergens: [], indivisible: false }] })}
        >
          {t('listing.dishes.add')}
        </button>
        {showExact('dishes')}
      </fieldset>

      <label>
        {t('listing.plates')} {check('quantity')}
        <input
          type="number"
          min={1}
          inputMode="numeric"
          value={form.plates ?? ''}
          onChange={(e) => update({ plates: e.target.value ? Number(e.target.value) : null })}
        />
      </label>
      {form.originalQuantity && (
        <p className="stl-hint">
          {t('listing.platesFrom', { value: form.originalQuantity.value, unit: form.originalQuantity.unit })}
        </p>
      )}
      {showErrors('plates')}

      <fieldset>
        <legend>
          {t('listing.cooked.label')} {check('cookedAt')}
        </legend>
        <input
          type="datetime-local"
          aria-label={t('listing.cooked.time')}
          disabled={Boolean(form.cookedAtUnknown)}
          value={toLocalInput(form.cookedAt)}
          onChange={(e) => update({ cookedAt: fromLocalInput(e.target.value) })}
        />
        <label className="stl-check">
          <input
            type="checkbox"
            checked={Boolean(form.cookedAtUnknown)}
            onChange={(e) => update({ cookedAtUnknown: e.target.checked }, true)}
          />
          {t('listing.cooked.notSure')}
        </label>
        {!form.cookedAt && <p className="stl-gap">{t('listing.gap.cookedAt')}</p>}
        {showErrors('cookedAt')}
      </fieldset>

      <label>
        {t('listing.holding.label')} {check('holdingState')}
        <select
          value={form.holdingState ?? ''}
          onChange={(e) => update({ holdingState: (e.target.value || null) as HoldingState | null }, true)}
        >
          <option value="">{t('listing.notSet')}</option>
          {HOLDING_STATES.map((h) => (
            <option key={h} value={h}>
              {t(`listing.holding.${h}`)}
            </option>
          ))}
        </select>
      </label>
      {!form.holdingState && <p className="stl-gap">{t('listing.gap.holdingState')}</p>}

      <fieldset>
        <legend>{t('listing.display.label')}</legend>
        {([true, false] as const).map((v) => (
          <label key={String(v)} className="stl-check">
            <input
              type="radio"
              name="servedOrDisplayed"
              checked={form.servedOrDisplayed === v}
              onChange={() => update({ servedOrDisplayed: v }, true)}
            />
            {t(v ? 'listing.yes' : 'listing.no')}
          </label>
        ))}
        {(form.servedOrDisplayed ?? null) === null && <p className="stl-gap">{t('listing.gap.servedOrDisplayed')}</p>}
      </fieldset>

      <fieldset>
        <legend>{t('listing.pickup.label')}</legend>
        <p>{form.pickupAddress?.text ?? t('listing.notSet')}</p>
        {showErrors('pickupAddress')}
        {(['start', 'end'] as const).map((edge) => (
          <label key={edge}>
            {t(`listing.pickup.${edge}`)}
            <input
              type="datetime-local"
              value={toLocalInput(form.pickupWindow?.[edge])}
              onChange={(e) => {
                const value = fromLocalInput(e.target.value);
                if (value && form.pickupWindow) update({ pickupWindow: { ...form.pickupWindow, [edge]: value } });
              }}
            />
          </label>
        ))}
        {showErrors('pickupWindow')}
      </fieldset>

      {needsCaterer && (
        <fieldset>
          <legend>{t('listing.caterer.label')}</legend>
          {(['name', 'fssaiNumber'] as const).map((k) => (
            <label key={k}>
              {t(`listing.caterer.${k}`)}
              <input
                value={form.catererLicence?.[k] ?? ''}
                inputMode={k === 'fssaiNumber' ? 'numeric' : undefined}
                onChange={(e) =>
                  update({ catererLicence: { name: '', fssaiNumber: '', ...form.catererLicence, [k]: e.target.value } })
                }
              />
            </label>
          ))}
          {showErrors('catererLicence')}
        </fieldset>
      )}


      {problems.length > 0 && (
        <div className="stl-problems">
          <h2>{t('listing.problems.title')}</h2>
          <ul>
            {problems.map((p) => (
              <li key={`${p.field}-${p.code}`}>{t(`listing.problem.${p.code}`, { defaultValue: t('listing.problem.OTHER') })}</li>
            ))}
          </ul>
        </div>
      )}

      {needTerms && <TermsUpdate onAccepted={() => setNeedTerms(false)} />}

      {deciding && preview ? (
        <DecisionSheet
          verdict={preview.verdict}
          expired={preview.expired}
          onDecide={async (body) => {
            try {
              await decide(body);
            } catch (e) {
              if (e instanceof ApiError && e.code === 'TERMS_UPDATE_REQUIRED') {
                setNeedTerms(true);
                setDeciding(false);
                return;
              }
              if (e instanceof ApiError && e.status === 422 && e.code === 'VALIDATION_FAILED') {
                setProblems(errorsFrom(e));
                setDeciding(false);
                return;
              }
              throw e;
            }
          }}
        />
      ) : (
        <div className="stl-cta">
          <span>
            {form.plates ? t('donorHome.plates', { count: form.plates }) : ''}
            {preview && <small> · {t(`foodSafety.verdict.${preview.verdict}`)}</small>}
          </span>
          <button type="button" className="primary stl-primary" disabled={!canConfirm || !preview} onClick={() => setDeciding(true)}>
            {t('listing.confirm')}
          </button>
        </div>
      )}
    </section>
  );
}
