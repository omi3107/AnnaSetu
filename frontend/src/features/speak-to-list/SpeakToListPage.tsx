import { useContext, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { ListingsApiContext } from './listingsApi';
import './speakToList.css';

/** Spec: docs/specs/speak-to-list.md. Voice capture lands in later tickets; "Fill in myself" always works. */
export function SpeakToListPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const listings = useContext(ListingsApiContext);
  const [state, setState] = useState<'idle' | 'creating' | 'error'>('idle');

  async function fillInMyself() {
    setState('creating');
    try {
      const listing = await listings.create();
      navigate(`/list/${listing.listingId}`);
    } catch {
      setState('error');
    }
  }

  return (
    <section className="stl-page">
      <h1>{t('pages.speakToList.title')}</h1>
      <button type="button" className="stl-primary" disabled={state === 'creating'} onClick={() => void fillInMyself()}>
        {t('listing.fillInMyself')}
      </button>
      {state === 'error' && <p role="alert">{t('listing.createFailed')}</p>}
    </section>
  );
}
