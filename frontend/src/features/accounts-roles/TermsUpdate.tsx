import { useContext, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { DonorApiContext, type Terms } from './donorApi';

/** New terms to accept before the next confirm (criterion 11, D91). */
export function TermsUpdate({ onAccepted }: { onAccepted(): void }) {
  const { t, i18n } = useTranslation();
  const donorApi = useContext(DonorApiContext);
  const [terms, setTerms] = useState<Terms | null>(null);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    donorApi.terms().then(setTerms, () => setFailed(true));
  }, [donorApi]);

  async function accept() {
    if (!terms) return;
    setBusy(true);
    setFailed(false);
    try {
      await donorApi.acceptTerms(terms.version);
      onAccepted();
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  const lines = terms ? (terms.text[i18n.language] ?? terms.text.en ?? []) : [];
  return (
    <section aria-labelledby="terms-update">
      <h2 id="terms-update">{t('donorSignUp.newTerms')}</h2>
      <ul>
        {lines.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      {failed && <p role="alert">{t('donorSignUp.error.load')}</p>}
      <button type="button" disabled={!terms || busy} onClick={() => void accept()}>
        {t('donorSignUp.agree')}
      </button>
    </section>
  );
}
