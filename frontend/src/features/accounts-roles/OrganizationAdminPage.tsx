
import { useCallback, useEffect, useState } from 'react';
import { useAuth, useServices } from '../../app/providers/AppProviders';
import type { OrgOverview } from '../../types/domain';
import './organization-admin.css';

export function OrganizationAdminPage() {
  const services = useServices();
  const { user, activeRole } = useAuth();

  const orgId =
    activeRole?.role === 'ORG_ADMIN' ? activeRole.scopeId : undefined;

  const [data, setData] = useState<OrgOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadDashboard = useCallback(async () => {
    if (!orgId) {
      setError('No organization is linked to this admin account.');
      setLoading(false);
      return;
    }

    try {
      setLoading(true);
      setError('');
      const result = await services.sites.getOrgOverview(orgId);
      setData(result);
    } catch {
      setError('Unable to load organization information. Please try again.');
    } finally {
      setLoading(false);
    }
  }, [services, orgId]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  if (loading) {
    return <main className="org-admin-page"><p>Loading organization dashboard...</p></main>;
  }

  if (error || !data) {
    return (
      <main className="org-admin-page">
        <div className="org-admin-error">
          <h2>Dashboard unavailable</h2>
          <p>{error || 'Organization information not found.'}</p>
          <button onClick={() => void loadDashboard()}>Try again</button>
        </div>
      </main>
    );
  }

  const { org, sites, volunteers, activeJobs, pendingOffers, impact } = data;
  const availableVolunteers = volunteers.filter((v) => v.available).length;

  return (
    <main className="org-admin-page">
      <header className="org-admin-header">
        <div>
          <span className="org-admin-eyebrow">ORGANIZATION MANAGEMENT</span>
          <h1>Welcome, {user?.name?.split(' ')[0] || 'Admin'}!</h1>
          <p>Here's what's happening across your organization.</p>
        </div>
        <button className="org-refresh-btn" onClick={() => void loadDashboard()}>
          ↻ Refresh
        </button>
      </header>

      <section className="org-profile-card">
        <div>
          <span className="org-admin-eyebrow">YOUR ORGANIZATION</span>
          <h2>{org.name}</h2>
          <p>{org.orgType} · {org.city}</p>
        </div>
        <span className={`org-status ${org.verificationStatus.toLowerCase()}`}>
          {org.verificationStatus}
        </span>
      </section>

      <section className="org-stats-grid">
        <article className="org-stat-card">
          <span>Meals served</span>
          <strong>{impact.mealsServed.toLocaleString('en-IN')}</strong>
          <small>Total meals delivered</small>
        </article>
        <article className="org-stat-card">
          <span>Food rescued</span>
          <strong>{impact.estimatedKg.toLocaleString('en-IN')} kg</strong>
          <small>Estimated food saved</small>
        </article>
        <article className="org-stat-card">
          <span>Deliveries</span>
          <strong>{impact.deliveriesCount}</strong>
          <small>Completed deliveries</small>
        </article>
        <article className="org-stat-card">
          <span>Active sites</span>
          <strong>{sites.length}</strong>
          <small>Registered locations</small>
        </article>
      </section>

      <section className="org-admin-grid">
        <article className="org-admin-panel">
          <div className="org-panel-heading">
            <h2>Site overview</h2>
            <span>{sites.length} sites</span>
          </div>

          {sites.length === 0 ? (
            <p className="org-empty">No sites registered yet.</p>
          ) : (
            <div className="org-list">
              {sites.map((site) => (
                <div className="org-list-row" key={site.siteId}>
                  <div>
                    <strong>{site.name}</strong>
                    <small>{site.area}, {site.city}</small>
                    <small>Capacity: {site.capacity} plates</small>
                  </div>
                  <span className={site.offersPausedUntil ? 'org-tag paused' : 'org-tag active'}>
                    {site.offersPausedUntil ? 'Paused' : 'Receiving offers'}
                  </span>
                </div>
              ))}
            </div>
          )}
        </article>

        <article className="org-admin-panel">
          <div className="org-panel-heading">
            <h2>Volunteer team</h2>
            <span>{volunteers.length} members</span>
          </div>

          <div className="org-volunteer-summary">
            <strong>{availableVolunteers}</strong>
            <span>Available volunteers</span>
          </div>

          {volunteers.length === 0 ? (
            <p className="org-empty">No volunteers registered yet.</p>
          ) : (
            <div className="org-list">
              {volunteers.map((volunteer) => (
                <div className="org-list-row" key={volunteer.userId}>
                  <div>
                    <strong>{volunteer.name}</strong>
                    <small>{volunteer.vehicle} · Capacity {volunteer.capacityPlates} plates</small>
                  </div>
                  <span className={volunteer.available ? 'org-tag active' : 'org-tag paused'}>
                    {volunteer.available ? 'Available' : 'Unavailable'}
                  </span>
                </div>
              ))}
            </div>
          )}
        </article>

        <article className="org-admin-panel">
          <div className="org-panel-heading">
            <h2>Active deliveries</h2>
            <span>{activeJobs.length} ongoing</span>
          </div>
          {activeJobs.length === 0 ? (
            <p className="org-empty">No active deliveries right now.</p>
          ) : (
            <div className="org-list">
              {activeJobs.map((job) => (
                <div className="org-list-row" key={job.jobId}>
                  <div>
                    <strong>{job.siteName}</strong>
                    <small>{job.pickupArea} · {job.plates} plates</small>
                  </div>
                  <span className="org-tag active">{job.state.replaceAll('_', ' ')}</span>
                </div>
              ))}
            </div>
          )}
        </article>

        <article className="org-admin-panel">
          <div className="org-panel-heading">
            <h2>Pending food offers</h2>
            <span>{pendingOffers.length} pending</span>
          </div>
          {pendingOffers.length === 0 ? (
            <p className="org-empty">No pending offers right now.</p>
          ) : (
            <div className="org-list">
              {pendingOffers.map((offer) => (
                <div className="org-list-row" key={offer.shareId}>
                  <div>
                    <strong>{offer.donorArea}</strong>
                    <small>{offer.siteName} · {offer.platesUnclaimed} plates</small>
                  </div>
                  <span className="org-tag pending">Awaiting response</span>
                </div>
              ))}
            </div>
          )}
        </article>
      </section>

      <footer className="org-admin-footer">
        <span>AnnaSetu · Organization Admin</span>
        <span>Safety rules notify. Humans decide.</span>
      </footer>
    </main>
  );
}
