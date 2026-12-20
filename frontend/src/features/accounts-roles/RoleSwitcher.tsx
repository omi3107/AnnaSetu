import { useContext, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import type { ActiveRole } from '../../lib/api/roles';
import { AuthContext } from './AuthContext';
import type { RoleMembership } from './types';

const label = (r: { role: string; scopeId?: string | null }) => (r.scopeId ? `${r.role}:${r.scopeId}` : r.role);

/** Header chip: active role; opens held, invited and "Become a Donor" (spec "Role switcher", D91). */
export function RoleSwitcher() {
  const { t } = useTranslation();
  const auth = useContext(AuthContext);
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  if (!auth?.me) return null;
  const { me, activeRole, switchRole } = auth;
  const held = me.roles.filter((r) => r.status === 'ACTIVE' || r.status === 'SUSPENDED');
  const invited = me.roles.filter((r) => r.status === 'INVITED');
  const isDonor = me.roles.some((r) => r.role === 'DONOR');

  function go(r: RoleMembership) {
    setOpen(false);
    const role: ActiveRole = r.scopeId ? { role: r.role, scopeId: r.scopeId } : { role: r.role };
    switchRole(role);
    navigate('/');
  }

  return (
    <div className="role-switcher">
      <button type="button" className="role-chip" aria-expanded={open} onClick={() => setOpen(!open)}>
        {activeRole ? t(`roles.${activeRole.role}`) : t('switcher.noRole')}
      </button>
      {open && (
        <div className="role-menu" role="menu">
          {held.map((r) => (
            <button
              key={label(r)}
              type="button"
              role="menuitemradio"
              aria-checked={activeRole ? label(activeRole) === label(r) : false}
              onClick={() => go(r)}
            >
              {t(`roles.${r.role}`)}
              {/* The id only tells two memberships of the same role apart. */}
              {r.scopeId && held.filter((h) => h.role === r.role).length > 1 && <span className="auth-muted"> · {r.scopeId}</span>}
              {r.status === 'SUSPENDED' && <span className="auth-muted"> ({t('switcher.suspended')})</span>}
            </button>
          ))}
          {invited.map((r) => (
            <button
              key={label(r)}
              type="button"
              role="menuitem"
              onClick={() => {
                setOpen(false);
                navigate(`/roles/${r.role}/${r.scopeId}/setup`);
              }}
            >
              {t(`roles.${r.role}`)} · {t('switcher.finishSetup')}
            </button>
          ))}
          {!isDonor && (
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setOpen(false);
                navigate('/welcome/donor');
              }}
            >
              {t('auth.welcome.becomeDonor')}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
