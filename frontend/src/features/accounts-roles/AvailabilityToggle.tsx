import { useContext, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { PushPrompt } from '../notifications/PushPrompt';
import { RolesApiContext, type VolunteerProfile } from './rolesApi';

/** Volunteer Availability on/off (D25), shown on the account page for the Volunteer role.
 * Turning it on is the moment to ask for push permission (notifications spec). */
export function AvailabilityToggle() {
  const { t } = useTranslation();
  const rolesApi = useContext(RolesApiContext);
  const [profile, setProfile] = useState<VolunteerProfile | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    rolesApi.volunteer().then(setProfile, () => setFailed(true));
  }, [rolesApi]);

  if (!profile) return failed ? <p role="alert">{t('setup.failed')}</p> : null;
  return (
    <>
    <label className="switch-row">
      <input
        type="checkbox"
        checked={profile.available}
        onChange={async (e) => {
          const available = e.target.checked;
          setFailed(false);
          try {
            setProfile(await rolesApi.updateVolunteer({ available }));
          } catch {
            setFailed(true);
          }
        }}
      />
      {t('setup.available')}
      {failed && <span className="auth-error"> {t('setup.failed')}</span>}
    </label>
    {profile.available && <PushPrompt />}
    </>
  );
}
