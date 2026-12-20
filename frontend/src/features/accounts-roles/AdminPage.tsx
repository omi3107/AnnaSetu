import { useCallback, useContext, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { AdminApiContext, SETTABLE, STATUSES, type AdminKind, type AdminRow, type AdminStatus } from './adminApi';
import './auth.css';

/** Platform Admin: Donors and Organizations by status; mark Verified / Suspended with a Reason (D14). */
export function AdminPage() {
  const { t } = useTranslation();
  const adminApi = useContext(AdminApiContext);
  const [kind, setKind] = useState<AdminKind>('donors');
  const [filter, setFilter] = useState<AdminStatus | ''>('');
  const [rows, setRows] = useState<AdminRow[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [editing, setEditing] = useState<AdminRow | null>(null);
  const [status, setStatus] = useState<AdminStatus>('ACTIVE');
  const [reason, setReason] = useState('');
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    setRows(null);
    setFailed(false);
    adminApi.list(kind, filter || undefined).then(setRows, () => setFailed(true));
  }, [adminApi, kind, filter]);
  useEffect(load, [load]);

  const idOf = (r: AdminRow) => r.donorId ?? r.orgId ?? '';
  const needsReason = status === 'SUSPENDED' && !reason.trim();

  async function save() {
    if (!editing) return;
    setSaving(true);
    try {
      await adminApi.setStatus(kind, idOf(editing), status, reason.trim() || undefined);
      setEditing(null);
      load();
    } catch {
      setFailed(true);
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="acct-page">
      <h1>{t('admin.title')}</h1>
      <div role="tablist">
        {(['donors', 'orgs'] as AdminKind[]).map((k) => (
          <button
            key={k}
            type="button"
            role="tab"
            aria-selected={kind === k}
            onClick={() => {
              setKind(k);
              setFilter('');
            }}
          >
            {t(`admin.${k}`)}
          </button>
        ))}
      </div>
      <label>
        {t('admin.filter')}
        <select value={filter} onChange={(e) => setFilter(e.target.value as AdminStatus | '')}>
          <option value="">{t('admin.all')}</option>
          {STATUSES[kind].map((s) => (
            <option key={s} value={s}>
              {t(`admin.status.${s}`)}
            </option>
          ))}
        </select>
      </label>
      {failed && <p role="alert">{t('admin.failed')}</p>}
      {!rows && !failed && <p aria-busy="true">{t('auth.loading')}</p>}
      {rows?.length === 0 && <p>{t('admin.empty')}</p>}
      {rows && rows.length > 0 && (
        <ul className="auth-list">
          {rows.map((r) => (
            <li key={idOf(r)}>
              <strong>{r.businessName ?? r.name ?? idOf(r)}</strong> · {t(`admin.status.${r.status}`)}
              {r.fssaiNumber && <span className="auth-muted"> · FSSAI {r.fssaiNumber}</span>}
              {r.statusReason && <span className="auth-muted"> · {r.statusReason}</span>}{' '}
              <button
                type="button"
                onClick={() => {
                  setEditing(r);
                  setStatus(SETTABLE[kind].includes(r.status) ? r.status : SETTABLE[kind][0]!);
                  setReason('');
                }}
              >
                {t('admin.change')}
              </button>
            </li>
          ))}
        </ul>
      )}
      {editing && (
        <div role="dialog" aria-label={t('admin.change')}>
          <label>
            {t('admin.newStatus')}
            <select value={status} onChange={(e) => setStatus(e.target.value as AdminStatus)}>
              {SETTABLE[kind].map((s) => (
                <option key={s} value={s}>
                  {t(`admin.status.${s}`)}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t('admin.reason')}
            <textarea value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} />
          </label>
          <button type="button" onClick={() => setEditing(null)}>
            {t('admin.cancel')}
          </button>{' '}
          <button type="button" disabled={saving || needsReason} onClick={() => void save()}>
            {t('admin.save')}
          </button>
        </div>
      )}
    </section>
  );
}
