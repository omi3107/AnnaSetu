import { type FormEvent, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { isLanguage, type Language } from '../../i18n';
import { ValidationError } from '../../lib/api';
import { NotificationSettings } from '../notifications/NotificationSettings';
import { useAuth } from './AuthContext';
import { AvailabilityToggle } from './AvailabilityToggle';
import './auth.css';

/** Profile: name, phone, language; notification settings; roles held; sign out (spec "Profile and settings"). */
export function AccountPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { me, activeRole, updateMe, signOut } = useAuth();
  const [name, setName] = useState(me?.name ?? '');
  const [phone, setPhone] = useState(me?.phone ?? '');
  const [language, setLanguage] = useState<Language>(me?.preferredLanguage ?? 'en');
  const [state, setState] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  async function save(e: FormEvent) {
    e.preventDefault();
    setState('saving');
    setFieldErrors({});
    try {
      await updateMe({ name: name.trim(), phone: phone.trim() || null, preferredLanguage: language });
      setState('saved');
    } catch (err) {
      const fields = err instanceof ValidationError ? (err.details.fields as { field: string; code: string }[]) : [];
      setFieldErrors(Object.fromEntries((fields ?? []).map((f) => [f.field, f.code])));
      setState('error');
    }
  }

  return (
    <section className="acct-page">
      <h1>{t('pages.account.title')}</h1>
      {activeRole?.role === 'VOLUNTEER' && <AvailabilityToggle />}
      <form onSubmit={save} className="auth-card" noValidate>
        <p className="auth-muted">{me?.email}</p>
        <label className="auth-field">
          {t('auth.profile.name')}
          <input value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" />
          {fieldErrors.name && <span className="auth-error">{t('auth.profile.nameInvalid')}</span>}
        </label>
        <label className="auth-field">
          {t('auth.profile.phone')}
          <input value={phone} onChange={(e) => setPhone(e.target.value)} inputMode="tel" autoComplete="tel" />
          {fieldErrors.phone && <span className="auth-error">{t('auth.profile.phoneInvalid')}</span>}
        </label>
        <label className="auth-field">
          {t('auth.profile.language')}
          <select value={language} onChange={(e) => isLanguage(e.target.value) && setLanguage(e.target.value)}>
            <option value="hi">{t('language.hi')}</option>
            <option value="en">{t('language.en')}</option>
          </select>
        </label>
        <button type="submit" disabled={state === 'saving'}>
          {t('auth.profile.save')}
        </button>
        {state === 'saved' && <p role="status">{t('auth.profile.saved')}</p>}
        {state === 'error' && (
          <p role="alert" className="auth-error">
            {t('auth.profile.saveFailed')}
          </p>
        )}
      </form>

      <NotificationSettings />

      <h2>{t('auth.profile.roles')}</h2>
      {me && me.roles.length > 0 ? (
        <ul className="auth-list">
          {me.roles.map((r) => (
            <li key={`${r.role}:${r.scopeId}`}>
              {t(`roles.${r.role}`)} · {t(`auth.status.${r.status}`)}
            </li>
          ))}
        </ul>
      ) : (
        <p className="auth-muted">{t('auth.profile.noRoles')}</p>
      )}

      <button
        type="button"
        onClick={async () => {
          await signOut();
          navigate('/sign-in', { replace: true });
        }}
      >
        {t('auth.signOut')}
      </button>
    </section>
  );
}
