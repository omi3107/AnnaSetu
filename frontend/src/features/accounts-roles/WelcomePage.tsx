import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { useAuth } from './AuthContext';
import './auth.css';

/** "No role yet" choose screen for a new account (spec: "Choose"). */
export function WelcomePage() {
  const { t } = useTranslation();
  const { me } = useAuth();
  const invited = me?.roles.filter((r) => r.status === 'INVITED') ?? [];
  return (
    <section className="acct-page">
      <h1>{t('auth.welcome.title')}</h1>
      <p>{t('auth.welcome.body')}</p>
      <ul className="auth-list">
        <li>
          <Link to="/welcome/donor">{t('auth.welcome.becomeDonor')}</Link>
        </li>
        <li>
          <button type="button" disabled>
            {t('auth.welcome.registerOrg')}
          </button>{' '}
          <span className="auth-muted">{t('auth.comingSoon')}</span>
        </li>
      </ul>
      <h2>{t('auth.welcome.invited')}</h2>
      {invited.length === 0 ? (
        <p className="auth-muted">{t('auth.welcome.noInvites')}</p>
      ) : (
        <ul className="auth-list">
          {invited.map((r) => (
            <li key={`${r.role}:${r.scopeId}`}>
              <Link to={`/roles/${r.role}/${r.scopeId}/setup`} className="auth-invite">
                {t(`roles.${r.role}`)} · {t('switcher.finishSetup')}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
