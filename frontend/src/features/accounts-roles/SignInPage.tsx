import { type FormEvent, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useLocation, useNavigate } from 'react-router';
import { WinterHero } from '../../design';
import { LanguageSwitch } from '../../i18n/LanguageSwitch';
import { useAuth } from './AuthContext';
import { CODE_LENGTH, CognitoError, type PendingSignIn } from './cognito';
import './auth.css';

/** Cognito allows 3 tries per code; after that the user must ask for a new one. */
export const MAX_CODE_TRIES = 3;
export const RESEND_AFTER_S = 30;
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

type Step = 'email' | 'sending' | 'code' | 'verifying';
type Problem = 'emailInvalid' | 'codeWrong' | 'codeExpired' | 'confirmed' | 'tooManyCodeTries' | 'tooManyTries' | 'network' | 'unknown';

function problemOf(e: unknown): Problem {
  if (!(e instanceof CognitoError)) return 'unknown';
  switch (e.code) {
    case 'CODE_WRONG':
      return 'codeWrong';
    case 'CODE_EXPIRED':
    case 'SESSION_EXPIRED':
      return 'codeExpired';
    case 'CONFIRMED_SIGN_IN_AGAIN':
      return 'confirmed';
    case 'TOO_MANY_TRIES':
      return 'tooManyTries';
    case 'NETWORK':
      return 'network';
    default:
      return 'unknown';
  }
}

/** Email one-time code sign-in (accounts-roles spec "Sign-in" states, D91). */
export function SignInPage() {
  const { t } = useTranslation();
  const { cognito, completeSignIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [step, setStep] = useState<Step>('email');
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [pending, setPending] = useState<PendingSignIn | null>(null);
  const [wrongTries, setWrongTries] = useState(0);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [resendIn, setResendIn] = useState(0);

  useEffect(() => {
    if (resendIn <= 0) return;
    const id = setTimeout(() => setResendIn((s) => s - 1), 1000);
    return () => clearTimeout(id);
  }, [resendIn]);

  const digits = CODE_LENGTH[pending?.kind ?? 'signIn'];

  async function sendCode(e?: FormEvent) {
    e?.preventDefault();
    const clean = email.trim().toLowerCase();
    if (!EMAIL.test(clean)) {
      setProblem('emailInvalid');
      return;
    }
    setProblem(null);
    setStep('sending');
    try {
      setPending(await cognito.start(clean));
      setCode('');
      setWrongTries(0);
      setResendIn(RESEND_AFTER_S);
      setStep('code');
    } catch (err) {
      setProblem(problemOf(err));
      setStep('email');
    }
  }

  async function resend() {
    if (!pending) return;
    setProblem(null);
    try {
      setPending(await cognito.resend(pending));
      setCode('');
      setWrongTries(0);
      setResendIn(RESEND_AFTER_S);
    } catch (err) {
      setProblem(problemOf(err));
    }
  }

  async function verify(e: FormEvent) {
    e.preventDefault();
    if (!pending || code.length !== digits || wrongTries >= MAX_CODE_TRIES) return;
    setStep('verifying');
    setProblem(null);
    let tokens;
    try {
      tokens = await cognito.verify(pending, code);
    } catch (err) {
      const p = problemOf(err);
      const tries = p === 'codeWrong' ? wrongTries + 1 : wrongTries;
      setWrongTries(tries);
      setProblem(tries >= MAX_CODE_TRIES ? 'tooManyCodeTries' : p);
      if (tries >= MAX_CODE_TRIES) setResendIn(0);
      setStep('code');
      return;
    }
    const me = await completeSignIn(tokens);
    const hasRole = me?.roles.some((r) => r.status !== 'INVITED') ?? false;
    // Back to where the person was going (e.g. a notification deep link), if it was in-app.
    const from = (location.state as { from?: string } | null)?.from;
    const back = from?.startsWith('/') && !from.startsWith('//') ? from : '/';
    navigate(hasRole ? back : '/welcome', { replace: true });
  }

  const locked = wrongTries >= MAX_CODE_TRIES;

  return (
    <main className="signin">
      <WinterHero className="signin__hero" actions={<LanguageSwitch />}>
        <div className="signin__brand">
          <Link to="/" aria-label={t('app.name')}>
            <img src="/icons/icon.svg" alt="" width="64" height="64" />
          </Link>
          <h1>{t('auth.welcomeHeading')}</h1>
          <p>{t('app.tagline')}</p>
        </div>
      </WinterHero>
      <div className="signin__card">
        {(step === 'email' || step === 'sending') && (
          <form onSubmit={sendCode} className="signin__form" noValidate>
            <h2>{t('auth.signInTitle')}</h2>
            <label className="auth-field">
              {t('auth.email')}
              <input
                type="email"
                autoComplete="email"
                inputMode="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                disabled={step === 'sending'}
              />
            </label>
            <button type="submit" disabled={step === 'sending'}>
              {step === 'sending' ? t('auth.sending') : t('auth.sendCode')}
            </button>
            {step === 'sending' && <p role="status">{t('auth.sending')}</p>}
          </form>
        )}

        {(step === 'code' || step === 'verifying') && pending && (
          <form onSubmit={verify} className="signin__form" noValidate>
            <h2>{t('auth.codeTitle')}</h2>
            <p className="auth-muted">{t('auth.codeSent', { email: pending.email, digits })}</p>
            <label className="auth-field">
              {t('auth.code', { digits })}
              <input
                className="auth-code"
                autoComplete="one-time-code"
                inputMode="numeric"
                maxLength={digits}
                value={code}
                onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, digits))}
                disabled={step === 'verifying' || locked}
              />
            </label>
            <button type="submit" disabled={step === 'verifying' || locked || code.length !== digits}>
              {step === 'verifying' ? t('auth.checking') : t('auth.signIn')}
            </button>
            <div className="auth-actions">
              <button type="button" onClick={() => void resend()} disabled={resendIn > 0}>
                {resendIn > 0 ? t('auth.resendIn', { seconds: resendIn }) : t('auth.resend')}
              </button>
              <button
                type="button"
                onClick={() => {
                  setStep('email');
                  setPending(null);
                  setProblem(null);
                }}
              >
                {t('auth.changeEmail')}
              </button>
            </div>
          </form>
        )}

        {problem && (
          <p role="alert" className="auth-error">
            {t(`auth.problem.${problem}`)}
          </p>
        )}
      </div>
      <Link to="/impact" className="signin__public">{t('auth.publicDashboard')}</Link>
    </main>
  );
}
