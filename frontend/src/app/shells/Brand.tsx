import { useTranslation } from 'react-i18next';

/** Our mark (public/icons/icon.svg) + name. */
export function Brand() {
  const { t } = useTranslation();
  return (
    <span className="brand">
      <img src="/icons/icon.svg" alt="" width="32" height="32" />
      <span className="brand__name">{t('app.name')}</span>
    </span>
  );
}
