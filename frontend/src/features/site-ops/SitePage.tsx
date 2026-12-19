
import { useCallback, useEffect, useState } from 'react';
import { useAuth, useServices } from '../../app/providers/AppProviders';
import type { Site } from '../../types/domain';
import './site-page.css';

export function SitePage() {
  const services = useServices();
  const { user, activeRole } = useAuth();

  const membership = user?.memberships.find(
    (item) =>
      activeRole !== null &&
      String(item.role) === String(activeRole) &&
      item.status === 'ACTIVE' &&
      Boolean(item.scopeId)
  );

  const siteId = membership?.scopeId;

  const [site, setSite] = useState<Site | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [counts, setCounts] = useState<Record<string, number>>({});

  const loadSite = useCallback(async () => {
    if (!siteId) {
      setError('No active site is linked to this account.');
      setLoading(false);
      return;
    }

    try {
      setLoading(true);
      setError('');

      const result = await services.sites.getSite(siteId);
      setSite(result);

      const initial: Record<string, number> = {};

      result.headcounts?.forEach((item) => {
        initial[item.mealServiceId] =
          item.headcount ?? Math.round(result.capacity * 0.7);
      });

      setCounts(initial);
    } catch {
      setError('Unable to load site information. Please try again.');
    } finally {
      setLoading(false);
    }
  }, [services, siteId]);

  useEffect(() => {
    void loadSite();
  }, [loadSite]);

  const saveHeadcount = async (mealServiceId: string) => {
    if (!site) return;

    try {
      setSaving(true);
      setError('');

      const updated = await services.sites.setHeadcount(
        site.siteId,
        new Date().toLocaleDateString('en-CA'),
        mealServiceId,
        counts[mealServiceId] ?? 0
      );

      setSite(updated);
    } catch {
      setError('Could not save headcount. Please try again.');
    } finally {
      setSaving(false);
    }
  };

  const togglePause = async () => {
    if (!site) return;

    try {
      setSaving(true);
      setError('');

      const updated = await services.sites.pauseOffers(
        site.siteId,
        !site.offersPausedUntil,
        'Updated by Site In-charge'
      );

      setSite(updated);
    } catch {
      setError('Could not update offer status.');
    } finally {
      setSaving(false);
    }
  };

  // Loading state
  if (loading) {
    return (
      <main className="site-page">
        <h1>My Site</h1>
        <div className="site-loading">
          Loading your site dashboard...
        </div>
      </main>
    );
  }

  // No site or loading error state
  if (!site) {
    return (
      <main className="site-page">
        <h1>My Site</h1>

        <div className="site-error">
          {error || 'Site not found.'}
        </div>

        <button
          className="site-button"
          onClick={() => void loadSite()}
        >
          Try again
        </button>
      </main>
    );
  }

  const paused = Boolean(
    site.offersPausedUntil &&
      new Date(site.offersPausedUntil).getTime() > Date.now()
  );

  const totalNeed = site.mealServices.reduce((total, meal) => {
    const summary = site.headcounts?.find(
      (item) => item.mealServiceId === meal.mealServiceId
    );

    const headcount =
      summary?.headcount ?? Math.round(site.capacity * 0.7);

    return total + Math.max(
      0,
      headcount - (summary?.platesReceived ?? 0)
    );
  }, 0);

  return (
    <main className="site-page">
      <header className="site-header">
        <div>
          <span className="site-eyebrow">
            ANNASETU · SITE OPERATIONS
          </span>

          <h1>{site.name}</h1>

          <p>
            {site.area}, {site.city} · Capacity {site.capacity} people
          </p>
        </div>

        <span className={`site-status ${paused ? 'paused' : 'active'}`}>
          {paused ? 'Offers paused' : 'Accepting offers'}
        </span>
      </header>

      {error && <div className="site-error">{error}</div>}

      <section className="site-stats">
        <article className="site-stat">
          <span>Daily capacity</span>
          <strong>{site.capacity}</strong>
          <small>People</small>
        </article>

        <article className="site-stat">
          <span>Storage capacity</span>
          <strong>{site.storagePlates}</strong>
          <small>Meal plates</small>
        </article>

        <article className="site-stat highlight">
          <span>Estimated meal need</span>
          <strong>{totalNeed}</strong>
          <small>Plates required</small>
        </article>
      </section>

      <section className="site-card">
        <div className="site-section-heading">
          <div>
            <span className="site-eyebrow">DAILY OPERATIONS</span>
            <h2>Meal services & headcount</h2>
            <p>
              Update the number of people expected for each meal.
            </p>
          </div>
        </div>

        <div className="meal-list">
          {site.mealServices.map((meal) => {
            const summary = site.headcounts?.find(
              (item) => item.mealServiceId === meal.mealServiceId
            );

            const estimated = summary?.headcount === undefined;
            const received = summary?.platesReceived ?? 0;

            const headcount =
              counts[meal.mealServiceId] ??
              summary?.headcount ??
              Math.round(site.capacity * 0.7);

            const need = Math.max(0, headcount - received);

            return (
              <article
                className="meal-card"
                key={meal.mealServiceId}
              >
                <div className="meal-top">
                  <div>
                    <h3>{meal.name}</h3>
                    <span>
                      {meal.start} – {meal.end}
                    </span>
                  </div>

                  {estimated && (
                    <span className="estimated-tag">
                      Estimated
                    </span>
                  )}
                </div>

                <label htmlFor={`count-${meal.mealServiceId}`}>
                  Expected people
                </label>

                <div className="count-row">
                  <input
                    id={`count-${meal.mealServiceId}`}
                    type="number"
                    min="0"
                    max={site.capacity}
                    value={headcount}
                    onChange={(event) =>
                      setCounts((previous) => ({
                        ...previous,
                        [meal.mealServiceId]: Math.min(
                          site.capacity,
                          Math.max(0, Number(event.target.value))
                        ),
                      }))
                    }
                  />

                  <button
                    className="site-button"
                    disabled={saving}
                    onClick={() =>
                      void saveHeadcount(meal.mealServiceId)
                    }
                  >
                    Save
                  </button>
                </div>

                <div className="meal-need">
                  <div>
                    <span>Plates received</span>
                    <strong>{received}</strong>
                  </div>

                  <div>
                    <span>Plates still needed</span>
                    <strong>{need}</strong>
                  </div>
                </div>

                {estimated && (
                  <p className="estimate-note">
                    Estimate uses 70% of site capacity until actual
                    headcount is entered.
                  </p>
                )}

                {summary?.yesterdayHeadcount !== undefined && (
                  <button
                    className="copy-button"
                    onClick={() =>
                      setCounts((previous) => ({
                        ...previous,
                        [meal.mealServiceId]:
                          summary.yesterdayHeadcount!,
                      }))
                    }
                  >
                    Copy yesterday's headcount (
                    {summary.yesterdayHeadcount})
                  </button>
                )}
              </article>
            );
          })}
        </div>
      </section>

      <section className="site-card pause-card">
        <div>
          <span className="site-eyebrow">OFFER MANAGEMENT</span>

          <h2>
            {paused ? 'Offers are paused' : 'Offers are active'}
          </h2>

          <p>
            {paused
              ? 'Your site is temporarily not accepting new food offers.'
              : 'Your site can currently receive suitable food offers.'}
          </p>
        </div>

        <button
          className={`site-button ${
            paused ? 'resume-button' : 'pause-button'
          }`}
          disabled={saving}
          onClick={() => void togglePause()}
        >
          {saving
            ? 'Updating...'
            : paused
              ? 'Resume offers'
              : 'Pause offers'}
        </button>
      </section>

      <section className="site-card">
        <span className="site-eyebrow">SITE INFORMATION</span>

        <h2>Site details</h2>

        <div className="site-details">
          <div>
            <span>Purpose</span>
            <strong>{site.purpose}</strong>
          </div>

          <div>
            <span>Diet supported</span>
            <strong>{site.diets.join(', ')}</strong>
          </div>

          <div>
            <span>Can reheat food</span>
            <strong>{site.canReheat ? 'Yes' : 'No'}</strong>
          </div>

          <div>
            <span>Site sensitivity</span>
            <strong>
              {site.sensitive ? 'Sensitive site' : 'Standard site'}
            </strong>
          </div>
        </div>
      </section>
    </main>
  );
}
