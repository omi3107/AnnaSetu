import { useContext, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate, useParams } from 'react-router';
import type { Role } from '../../lib/api/roles';
import { useAuth } from './AuthContext';
import { RolesApiContext, VEHICLES, type OnboardBody, type Vehicle } from './rolesApi';
import './auth.css';

export const HYGIENE_RULES = ['hands', 'covered', 'hotCold', 'noOpen', 'report'] as const;

/** First-time details for an invited role, then switch (criterion 7, D20, D91). */
export function RoleSetupPage() {
  const { t } = useTranslation();
  const { role = '', scopeId = '' } = useParams();
  const rolesApi = useContext(RolesApiContext);
  const { reloadMe, switchRole, me } = useAuth();
  const navigate = useNavigate();

  const [vehicle, setVehicle] = useState<Vehicle>('SCOOTER');
  const [plates, setPlates] = useState(String(VEHICLES.SCOOTER));
  const [training, setTraining] = useState(false);
  const [name, setName] = useState(me?.name ?? '');
  const [phone, setPhone] = useState(me?.phone ?? '');
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  const isVolunteer = role === 'VOLUNTEER';
  const platesOk = /^\d+$/.test(plates) && Number(plates) > 0;

  async function finish(body: OnboardBody) {
    setBusy(true);
    setFailed(false);
    try {
      await rolesApi.onboard(role, scopeId, body);
      await reloadMe();
      switchRole({ role: role as Role, scopeId });
      navigate('/');
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  function submitDetails(e: FormEvent) {
    e.preventDefault();
    if (isVolunteer) {
      if (platesOk) setTraining(true);
      return;
    }
    if (name.trim()) void finish({ name: name.trim(), ...(phone.trim() ? { phone: phone.trim() } : {}) });
  }

  return (
    <section>
      <h1>{t('setup.title', { role: t(`roles.${role}`, { defaultValue: role }) })}</h1>
      {!training ? (
        <form onSubmit={submitDetails}>
          {isVolunteer ? (
            <>
              <label>
                {t('setup.vehicle')}
                <select
                  value={vehicle}
                  onChange={(e) => {
                    const v = e.target.value as Vehicle;
                    setVehicle(v);
                    setPlates(String(VEHICLES[v]));
                  }}
                >
                  {(Object.keys(VEHICLES) as Vehicle[]).map((v) => (
                    <option key={v} value={v}>
                      {t(`setup.vehicles.${v}`)}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {t('setup.plates')}
                <input inputMode="numeric" value={plates} aria-invalid={!platesOk} onChange={(e) => setPlates(e.target.value)} />
              </label>
            </>
          ) : (
            <>
              <label>
                {t('auth.profile.name')}
                <input value={name} onChange={(e) => setName(e.target.value)} />
              </label>
              <label>
                {t('auth.profile.phone')}
                <input value={phone} onChange={(e) => setPhone(e.target.value)} />
              </label>
            </>
          )}
          <button type="submit" disabled={busy || (isVolunteer ? !platesOk : !name.trim())}>
            {isVolunteer ? t('donorSignUp.next') : t('setup.finish')}
          </button>
        </form>
      ) : (
        <div>
          <h2>{t('setup.trainingTitle')}</h2>
          <ul>
            {HYGIENE_RULES.map((k) => (
              <li key={k}>{t(`setup.rules.${k}`)}</li>
            ))}
          </ul>
          <button
            type="button"
            disabled={busy}
            onClick={() => void finish({ vehicle, capacityPlates: Number(plates), trainingCompleted: true })}
          >
            {t('setup.readIt')}
          </button>
        </div>
      )}
      {failed && <p role="alert">{t('setup.failed')}</p>}
    </section>
  );
}
