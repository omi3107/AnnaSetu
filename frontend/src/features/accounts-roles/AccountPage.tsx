
import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate, Link } from 'react-router';
import {
  ArrowRight,
  Building2,
  HandHeart,
  Mail,
  ShieldCheck,
  Truck,
  Users,
} from 'lucide-react';

import { useAuth, useServices } from '../../app/providers/AppProviders';
import { Button, Card, InputField } from '../../components/ui';
import { ErrorBanner, MockModeBadge, toFriendlyErrorMessage } from '../../components/common';
import type { Role } from '../../lib/api';
import type { RoleMembership } from '../../types';
import { DonorRegistration } from './DonorRegistration';
import './account.css';

type Screen = 'email' | 'otp' | 'roles' | 'no-role' | 'register';

const ROLE_DETAILS: Record<Role, { label: string; description: string; icon: typeof HandHeart; path: string }> = {
  DONOR: {
    label: 'Food Donor',
    description: 'Share surplus food with people who need it.',
    icon: HandHeart,
    path: '/list',
  },
  SITE_INCHARGE: {
    label: 'Site In-charge',
    description: 'Manage food offers and site operations.',
    icon: Building2,
    path: '/site',
  },
  VOLUNTEER: {
    label: 'Volunteer',
    description: 'Pick up and deliver surplus food.',
    icon: Truck,
    path: '/jobs',
  },
  ORG_ADMIN: {
    label: 'Organization Admin',
    description: 'Coordinate your organization’s food rescue work.',
    icon: Users,
    path: '/offers',
  },
  PLATFORM_ADMIN: {
    label: 'Platform Admin',
    description: 'Oversee the AnnaSetu platform.',
    icon: ShieldCheck,
    path: '/impact',
  },
};

export function AccountPage() {
  const services = useServices();
  const { setSignedInSession, switchRole } = useAuth();
  const navigate = useNavigate();

  const [screen, setScreen] = useState<Screen>('email');
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [hint, setHint] = useState('');
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [memberships, setMemberships] = useState<RoleMembership[]>([]);

  useEffect(() => {
    if (secondsLeft <= 0) return;

    const timer = window.setTimeout(() => {
      setSecondsLeft((seconds) => Math.max(0, seconds - 1));
    }, 1000);

    return () => window.clearTimeout(timer);
  }, [secondsLeft]);

  const sendCode = async (event?: FormEvent<HTMLFormElement>) => {
    event?.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const result = await services.auth.sendCode({
        email: email.trim().toLowerCase(),
      });
      setHint(result.hint ?? 'A verification code has been sent to your email.');
      setScreen('otp');
      setSecondsLeft(30);
    } catch (err) {
      setError(toFriendlyErrorMessage(err, 'Could not send the verification code.'));
    } finally {
      setLoading(false);
    }
  };

  const continueToRole = (membership: RoleMembership) => {
    switchRole({
      role: membership.role,
      scopeId: membership.scopeId,
    });

    navigate(ROLE_DETAILS[membership.role].path);
  };

  const verifyCode = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const result = await services.auth.verifyCode({
        email: email.trim().toLowerCase(),
        code: code.trim(),
      });

      setSignedInSession(result.user, result.token);

      const activeMemberships = result.user.memberships.filter(
        (membership) => membership.status === 'ACTIVE',
      );

      setMemberships(activeMemberships);

      if (result.user.lastActiveRole) {
        const [role, scopeId] = result.user.lastActiveRole.split(':') as [Role, string?];

        const previousMembership = activeMemberships.find(
          (membership) =>
            membership.role === role &&
            (membership.scopeId ?? undefined) === (scopeId || undefined),
        );

        if (previousMembership) {
          navigate(ROLE_DETAILS[previousMembership.role].path);
          return;
        }
      }

      if (activeMemberships.length === 1) {
        const membership = activeMemberships[0];

        if (membership) {
          continueToRole(membership);
          return;
        }
      }

      setScreen(activeMemberships.length > 1 ? 'roles' : 'no-role');
    } catch (err) {
      setError(toFriendlyErrorMessage(err, 'Verification failed. Please try again.'));
    } finally {
      setLoading(false);
    }
  };

  const changeEmail = () => {
    setCode('');
    setHint('');
    setError(null);
    setScreen('email');
  };

  // Show donor registration after successful sign-in.
  if (screen === 'register') {
    return (
      <DonorRegistration
        onBack={() => {
          setError(null);
          setScreen('no-role');
        }}
      />
    );
  }

  return (
    <main className="account-auth">
      <section className="account-auth__intro">
        <span className="account-auth__eyebrow">WELCOME TO ANNASETU</span>

        <h1>
          Good food deserves<br />a second chance.
        </h1>

        <p>
          Sign in to help connect surplus food with communities
          that need it. Every meal saved makes a difference.
        </p>

        <div className="account-auth__promise">
          <span className="account-auth__promise-icon">
            <HandHeart size={22} />
          </span>

          <div>
            <strong>One platform. Many helping hands.</strong>
            <span>Donors · Organizations · Volunteers</span>
          </div>
        </div>
      </section>

      <section className="account-auth__panel">
        <Card className="account-auth__card">
          <div className="account-auth__top">
            <div>
              <span className="account-auth__eyebrow">YOUR ANNASETU ACCOUNT</span>

              <h2>
                {screen === 'email' && 'Welcome back'}
                {screen === 'otp' && 'Check your email'}
                {screen === 'roles' && 'Choose your workspace'}
                {screen === 'no-role' && 'You’re almost there'}
              </h2>

              <p>
                {screen === 'email' && 'Enter your email to receive a secure sign-in code.'}
                {screen === 'otp' && 'Enter the six-digit code to continue.'}
                {screen === 'roles' && 'Select the role you want to continue with.'}
                {screen === 'no-role' && 'Your account is ready. Choose a role to get started.'}
              </p>
            </div>

            <div className="account-auth__icon">
              <Mail size={23} />
            </div>
          </div>

          <div className="account-auth__demo">
            <MockModeBadge />
          </div>

          <ErrorBanner error={error} />

          {screen === 'email' && (
            <form onSubmit={sendCode}>
              <InputField
                label="Email address"
                type="email"
                placeholder="you@example.com"
                autoComplete="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
              />

              <Button
                type="submit"
                size="lg"
                loading={loading}
                disabled={!email.trim()}
              >
                Send verification code <ArrowRight size={18} />
              </Button>

              <p className="account-auth__secure">
                <ShieldCheck size={15} />
                Passwordless sign-in. No password required.
              </p>
            </form>
          )}

          {screen === 'otp' && (
            <form onSubmit={verifyCode}>
              <div className="account-auth__sent">
                <Mail size={18} />
                <span>
                  Code sent to <strong>{email}</strong>
                </span>
              </div>

              <InputField
                label="6-digit verification code"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                placeholder="Enter 6 digits"
                maxLength={6}
                value={code}
                onChange={(event) =>
                  setCode(event.target.value.replace(/\D/g, '').slice(0, 6))
                }
                hint="For the demo, use any six digits, such as 123456."
                required
              />

              <Button
                type="submit"
                size="lg"
                loading={loading}
                disabled={code.length !== 6}
              >
                Verify and continue <ArrowRight size={18} />
              </Button>

              <div className="account-auth__otp-actions">
                <button type="button" onClick={changeEmail}>
                  Change email
                </button>

                <button
                  type="button"
                  disabled={secondsLeft > 0 || loading}
                  onClick={() => void sendCode()}
                >
                  {secondsLeft > 0 ? `Resend in ${secondsLeft}s` : 'Resend code'}
                </button>
              </div>

              {hint && <p className="account-auth__hint">{hint}</p>}
            </form>
          )}

          {screen === 'roles' && (
            <div className="account-auth__roles">
              {memberships.map((membership) => {
                const details = ROLE_DETAILS[membership.role];
                const Icon = details.icon;

                return (
                  <button
                    type="button"
                    className="account-auth__role"
                    key={`${membership.role}-${membership.scopeId ?? 'default'}`}
                    onClick={() => continueToRole(membership)}
                  >
                    <span className="account-auth__role-icon">
                      <Icon size={21} />
                    </span>

                    <span>
                      <strong>{details.label}</strong>
                      <small>{membership.scopeName || details.description}</small>
                    </span>

                    <ArrowRight size={18} />
                  </button>
                );
              })}
            </div>
          )}

          {screen === 'no-role' && (
            <div className="account-auth__no-role">
              <div className="account-auth__role-icon">
                <HandHeart size={24} />
              </div>

              <h3>Choose how you want to help</h3>

              <p>
                Your account is ready. Register as a food donor
                to start sharing surplus food with communities.
              </p>

              <Button onClick={() => setScreen('register')}>
                Become a food donor <ArrowRight size={18} />
              </Button>

              <Button variant="outline" onClick={() => navigate('/')}>
                Explore AnnaSetu
              </Button>
            </div>
          )}

          <div className="account-auth__footer">
            <span>Want to see the difference we make?</span>
            <Link to="/impact">
              Explore public impact <ArrowRight size={14} />
            </Link>
          </div>
        </Card>
      </section>
    </main>
  );
}
