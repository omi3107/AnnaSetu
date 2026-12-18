import type { ParseKeys } from 'i18next';
import { useTranslation } from 'react-i18next';

/** Stand-in screen until a feature's UI ticket lands. */
export function PlaceholderPage({ titleKey }: { titleKey: ParseKeys }) {
  const { t } = useTranslation();
  return (
    <section>
      <h1>{t(titleKey)}</h1>
      <p>{t('pages.placeholder')}</p>
    </section>
  );
}
