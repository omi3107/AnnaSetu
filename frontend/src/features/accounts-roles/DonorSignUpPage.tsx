import { useContext, useEffect, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { ApiError } from '../../lib/api';
import { useAuth } from './AuthContext';
import { DonorApiContext, type Place, type Terms } from './donorApi';
import { PinMap } from './PinMap';
import './auth.css';

/** Mirrors backend `config/donor_types.json` (D45; D15, D70 licence rules). */
export const DONOR_TYPES = {
  CATERER: 'OWN',
  VENUE: 'OWN',
  FUNCTION_ORGANIZER: 'CATERER',
  RELIGIOUS_PLACE: 'OWN_OR_CATERER',
  PARTY_ORGANIZER: 'OWN',
  RESTAURANT_HOTEL: 'OWN',
} as const;
type DonorType = keyof typeof DONOR_TYPES;

const FSSAI = /^[12]\d{13}$/;

type Step = 'type' | 'business' | 'address' | 'terms' | 'done';

interface FieldError {
  field: string;
  code: string;
}

/** Donor sign-up steps (accounts-roles spec "Donor sign-up"; D76, D91). */
export function DonorSignUpPage() {
  const { t, i18n } = useTranslation();
  const donorApi = useContext(DonorApiContext);
  const { reloadMe, switchRole } = useAuth();

  const [step, setStep] = useState<Step>('type');
  const [donorType, setDonorType] = useState<DonorType | null>(null);
  const [businessName, setBusinessName] = useState('');
  const [useCaterer, setUseCaterer] = useState(false);
  const [fssai, setFssai] = useState('');
  const [catererName, setCatererName] = useState('');
  const [catererFssai, setCatererFssai] = useState('');
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<Place[] | null>(null);
  const [place, setPlace] = useState<Place | null>(null);
  const [locationDenied, setLocationDenied] = useState(false);
  const [terms, setTerms] = useState<Terms | null>(null);
  const [agreed, setAgreed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<'load' | 'search' | 'submit' | 'already' | null>(null);
  const [fieldErrors, setFieldErrors] = useState<FieldError[]>([]);

  const rule = donorType ? DONOR_TYPES[donorType] : 'OWN';
  const caterer = rule === 'CATERER' || (rule === 'OWN_OR_CATERER' && useCaterer);

  useEffect(() => {
    if (step !== 'terms' || terms) return;
    donorApi.terms().then(setTerms, () => setError('load'));
  }, [step, terms, donorApi]);

  const licenceOk = caterer
    ? catererName.trim() !== '' && FSSAI.test(catererFssai.trim())
    : FSSAI.test(fssai.trim());
  const businessOk = businessName.trim() !== '' && licenceOk;

  async function search(e: FormEvent) {
    e.preventDefault();
    if (query.trim().length < 2) return;
    setBusy(true);
    setError(null);
    try {
      setResults(await donorApi.searchPlaces(query.trim()));
    } catch {
      setError('search');
    } finally {
      setBusy(false);
    }
  }

  function useMyLocation() {
    if (!navigator.geolocation) {
      setLocationDenied(true);
      return;
    }
    navigator.geolocation.getCurrentPosition(
      async ({ coords }) => {
        try {
          const [found] = await donorApi.reversePlace(coords.latitude, coords.longitude);
          if (found) setPlace(found);
        } catch {
          setError('search');
        }
      },
      () => setLocationDenied(true),
    );
  }

  async function submit() {
    if (!donorType || !place || !terms) return;
    setBusy(true);
    setError(null);
    setFieldErrors([]);
    try {
      const out = await donorApi.signUp({
        donorType,
        businessName: businessName.trim(),
        fssaiNumber: caterer ? null : fssai.trim(),
        licensedCaterer: caterer ? { name: catererName.trim(), fssaiNumber: catererFssai.trim() } : null,
        pickupAddress: place,
        termsVersion: terms.version,
      });
      await reloadMe();
      switchRole({ role: 'DONOR', scopeId: out.donor.donorId });
      setStep('done');
    } catch (e) {
      const fields = e instanceof ApiError ? (e.details.fields as FieldError[] | undefined) : undefined;
      if (fields?.length) setFieldErrors(fields);
      setError(e instanceof ApiError && e.code === 'ALREADY_DONOR' ? 'already' : 'submit');
    } finally {
      setBusy(false);
    }
  }

  const back = (to: Step) => (
    <button type="button" onClick={() => setStep(to)}>
      {t('donorSignUp.back')}
    </button>
  );
  const termsText = terms ? (terms.text[i18n.language] ?? terms.text.en ?? []) : [];

  return (
    <section>
      <h1>{t('donorSignUp.title')}</h1>

      {step === 'type' && (
        <fieldset>
          <legend>{t('donorSignUp.typeQuestion')}</legend>
          <ul className="auth-list">
            {(Object.keys(DONOR_TYPES) as DonorType[]).map((code) => (
              <li key={code}>
                <button
                  type="button"
                  onClick={() => {
                    setDonorType(code);
                    setStep('business');
                  }}
                >
                  {t(`donorSignUp.types.${code}`)}
                </button>
              </li>
            ))}
          </ul>
        </fieldset>
      )}

      {step === 'business' && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (businessOk) setStep('address');
          }}
        >
          <label>
            {t('donorSignUp.businessName')}
            <input value={businessName} onChange={(e) => setBusinessName(e.target.value)} />
          </label>
          {rule === 'OWN_OR_CATERER' && (
            <label>
              <input type="checkbox" checked={useCaterer} onChange={(e) => setUseCaterer(e.target.checked)} />
              {t('donorSignUp.useCaterer')}
            </label>
          )}
          {rule === 'CATERER' && <p className="auth-muted">{t('donorSignUp.catererRequired')}</p>}
          {caterer ? (
            <>
              <label>
                {t('listing.caterer.name')}
                <input value={catererName} onChange={(e) => setCatererName(e.target.value)} />
              </label>
              <LicenceInput label={t('listing.caterer.fssaiNumber')} value={catererFssai} onChange={setCatererFssai} />
            </>
          ) : (
            <LicenceInput label={t('donorSignUp.fssaiNumber')} value={fssai} onChange={setFssai} />
          )}
          {back('type')}{' '}
          <button type="submit" disabled={!businessOk}>
            {t('donorSignUp.next')}
          </button>
        </form>
      )}

      {step === 'address' && (
        <div>
          <form onSubmit={search}>
            <label>
              {t('donorSignUp.searchAddress')}
              <input value={query} onChange={(e) => setQuery(e.target.value)} />
            </label>{' '}
            <button type="submit" disabled={busy || query.trim().length < 2}>
              {t('donorSignUp.search')}
            </button>
          </form>
          {!locationDenied ? (
            <button type="button" onClick={useMyLocation}>
              {t('donorSignUp.useMyLocation')}
            </button>
          ) : (
            <p className="auth-muted">{t('donorSignUp.locationDenied')}</p>
          )}
          {results && results.length === 0 && <p>{t('donorSignUp.noResults')}</p>}
          {results && results.length > 0 && (
            <ul className="auth-list">
              {results.map((r) => (
                <li key={`${r.lat},${r.lng}`}>
                  <button type="button" onClick={() => setPlace(r)}>
                    {r.text}
                  </button>
                </li>
              ))}
            </ul>
          )}
          {place && (
            <PinMap
              lat={place.lat}
              lng={place.lng}
              onMove={(lat, lng) => {
                // Keep the dragged point; refresh area/city from it when possible.
                setPlace({ ...place, lat, lng });
                donorApi.reversePlace(lat, lng).then(
                  ([near]) => near && setPlace({ ...near, lat, lng }),
                  () => undefined,
                );
              }}
            />
          )}
          {place && (
            <p>
              {t('donorSignUp.chosen')}: <strong>{place.text}</strong> ({place.area})
            </p>
          )}
          {back('business')}{' '}
          <button type="button" disabled={!place} onClick={() => setStep('terms')}>
            {t('donorSignUp.next')}
          </button>
        </div>
      )}

      {step === 'terms' && (
        <div>
          {!terms && !error && <p>{t('auth.loading')}</p>}
          <ul>
            {termsText.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
          <label>
            <input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
            {t('donorSignUp.agree')}
          </label>
          {back('address')}{' '}
          <button type="button" disabled={!agreed || !terms || busy} onClick={() => void submit()}>
            {busy ? t('donorSignUp.sending') : t('donorSignUp.finish')}
          </button>
        </div>
      )}

      {step === 'done' && (
        <div>
          <p>{t('donorSignUp.done')}</p>
          <Link to="/list">{t('donorSignUp.listFood')}</Link>
        </div>
      )}

      {error && (
        <div role="alert">
          <p>{t(`donorSignUp.error.${error}`)}</p>
          {fieldErrors.length > 0 && (
            <ul>
              {fieldErrors.map((f) => (
                <li key={f.field + f.code}>
                  {f.field}: {f.code}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}

function LicenceInput({ label, value, onChange }: { label: string; value: string; onChange(v: string): void }) {
  const { t } = useTranslation();
  const invalid = value.trim() !== '' && !FSSAI.test(value.trim());
  return (
    <label>
      {label}
      <input inputMode="numeric" value={value} aria-invalid={invalid} onChange={(e) => onChange(e.target.value)} />
      {invalid && <span className="auth-error">{t('donorSignUp.licenceInvalid')}</span>}
    </label>
  );
}
