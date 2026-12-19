
import { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useServices } from '../../app/providers/AppProviders';
import type { Job, Offer, VolunteerProfile } from '../../types/domain';
import './jobs-page.css';

export function JobsPage() {
  const services = useServices();
  const { t } = useTranslation();

  const [profile, setProfile] = useState<VolunteerProfile | null>(null);
  const [offers, setOffers] = useState<Offer[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError('');

    try {
      const volunteer = await services.jobs.getVolunteerProfile();

      const [availableOffers, myJobs] = await Promise.all([
        services.jobs.getOpenShares(volunteer.orgId),
        services.jobs.getMyJobs(),
      ]);

      setProfile(volunteer);
      setOffers(availableOffers);
      setJobs(myJobs);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Could not load volunteer dashboard.',
      );
    } finally {
      setLoading(false);
    }
  }, [services]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  async function updateAvailability() {
    if (!profile) return;

    setBusy('availability');
    setError('');

    try {
      const updated = await services.jobs.updateVolunteerProfile({
        available: !profile.available,
      });
      setProfile(updated);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Could not update availability.',
      );
    } finally {
      setBusy('');
    }
  }

  async function claimOffer(offer: Offer) {
    setBusy(offer.shareId);
    setError('');

    try {
      await services.jobs.claimShare(offer.shareId, {
        plates: offer.platesUnclaimed,
      });
      await loadDashboard();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Could not claim this offer.',
      );
    } finally {
      setBusy('');
    }
  }

  async function completeTraining() {
    setBusy('training');
    setError('');

    try {
      const updated = await services.jobs.completeTraining();
      setProfile(updated);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Could not update training.',
      );
    } finally {
      setBusy('');
    }
  }

  async function startTrip(jobId: string) {
    setBusy(jobId);
    setError('');

    try {
      await services.jobs.startTrip(jobId);
      await loadDashboard();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Could not start the trip.',
      );
    } finally {
      setBusy('');
    }
  }

  async function releaseJob(jobId: string) {
    const reason = window.prompt(
      'Please enter why you are releasing this job:',
    );

    if (!reason?.trim()) return;

    setBusy(jobId);
    setError('');

    try {
      await services.jobs.releaseJob(jobId, reason.trim());
      await loadDashboard();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Could not release this job.',
      );
    } finally {
      setBusy('');
    }
  }

  // Keep the translated heading visible while dashboard data loads.
  if (loading) {
    return (
      <main className="volunteer-page">
        <h1>{t('pages.jobs.title')}</h1>
        <p className="volunteer-loading">
          Loading your volunteer dashboard...
        </p>
      </main>
    );
  }

  if (!profile) {
    return (
      <main className="volunteer-page">
        <h1>{t('pages.jobs.title')}</h1>
        <div className="volunteer-error">
          {error || 'Volunteer profile is not available.'}
          <button onClick={() => void loadDashboard()}>
            Retry
          </button>
        </div>
      </main>
    );
  }

  const activeJobs = jobs.filter(
    (job) =>
      ![
        'DELIVERED',
        'CANCELLED',
        'DISCARDED',
        'REJECTED_AT_PICKUP',
      ].includes(job.state),
  );

  const deliveredJobs = jobs.filter(
    (job) => job.state === 'DELIVERED',
  );

  return (
    <main className="volunteer-page">
      <header className="volunteer-header">
        <div>
          <span className="volunteer-eyebrow">
            ANNASetu VOLUNTEER NETWORK
          </span>
          <h1>{t('pages.jobs.title')}</h1>
          <p>Help surplus food reach the people who need it.</p>
        </div>

        <button
          className={`availability-button ${
            profile.available ? 'is-available' : ''
          }`}
          onClick={() => void updateAvailability()}
          disabled={busy === 'availability'}
        >
          {busy === 'availability'
            ? 'Updating...'
            : profile.available
              ? '● Available'
              : '○ Currently unavailable'}
        </button>
      </header>

      {error && (
        <div className="volunteer-error">
          {error}
        </div>
      )}

      <section className="volunteer-stats">
        <article className="volunteer-stat">
          <span>Active jobs</span>
          <strong>{activeJobs.length}</strong>
        </article>

        <article className="volunteer-stat">
          <span>Deliveries completed</span>
          <strong>{deliveredJobs.length}</strong>
        </article>

        <article className="volunteer-stat">
          <span>Carrying capacity</span>
          <strong>{profile.capacityPlates} plates</strong>
        </article>

        <article className="volunteer-stat">
          <span>Reliability score</span>
          <strong>{profile.reliabilityScore}</strong>
        </article>
      </section>

      <section className="volunteer-profile">
        <div>
          <h2>Your volunteer profile</h2>
          <p>{profile.name}</p>
          <span>
            Vehicle: {profile.vehicle} · Capacity:{' '}
            {profile.capacityPlates} plates
          </span>
        </div>

        <div className="training-box">
          <div>
            <strong>Food safety training</strong>
            <p>
              {profile.trainingCompletedAt
                ? 'Training completed'
                : 'Complete your training to support safe food deliveries.'}
            </p>
          </div>

          {!profile.trainingCompletedAt && (
            <button
              className="volunteer-secondary-button"
              onClick={() => void completeTraining()}
              disabled={busy === 'training'}
            >
              {busy === 'training'
                ? 'Saving...'
                : 'Mark training complete'}
            </button>
          )}
        </div>
      </section>

      <section className="volunteer-section">
        <div className="volunteer-section-heading">
          <div>
            <span className="volunteer-eyebrow">
              HELP SOMEONE TODAY
            </span>
            <h2>Available food pickups</h2>
          </div>

          <span className="volunteer-count">
            {offers.length} offers
          </span>
        </div>

        {offers.length === 0 ? (
          <div className="volunteer-empty">
            <span>🍲</span>
            <h3>No available offers right now</h3>
            <p>
              New food pickup opportunities will appear here.
            </p>
          </div>
        ) : (
          <div className="volunteer-grid">
            {offers.map((offer) => (
              <article
                className="volunteer-offer-card"
                key={offer.shareId}
              >
                <div className="offer-card-top">
                  <span
                    className={`verdict-pill ${offer.verdict.toLowerCase()}`}
                  >
                    {offer.verdict}
                  </span>

                  {offer.expired && (
                    <span className="expired-pill">
                      Expired
                    </span>
                  )}
                </div>

                <h3>{offer.siteName}</h3>

                <p className="offer-area">
                  Pickup area: {offer.donorArea}
                </p>

                <div className="offer-details">
                  <div>
                    <span>Available plates</span>
                    <strong>{offer.platesUnclaimed}</strong>
                  </div>

                  <div>
                    <span>Meal service</span>
                    <strong>
                      {offer.mealServiceName || 'Not specified'}
                    </strong>
                  </div>
                </div>

                <p className="offer-safe-time">
                  Safe until:{' '}
                  {new Date(offer.safeUntil).toLocaleString()}
                </p>

                <button
                  className="volunteer-primary-button"
                  disabled={
                    busy === offer.shareId ||
                    !profile.available ||
                    offer.expired ||
                    offer.verdict === 'UNSAFE' ||
                    offer.platesUnclaimed <= 0
                  }
                  onClick={() => void claimOffer(offer)}
                >
                  {busy === offer.shareId
                    ? 'Claiming...'
                    : 'Claim pickup'}
                </button>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="volunteer-section">
        <div className="volunteer-section-heading">
          <div>
            <span className="volunteer-eyebrow">
              YOUR DELIVERY ACTIVITY
            </span>
            <h2>My assigned jobs</h2>
          </div>

          <span className="volunteer-count">
            {jobs.length} jobs
          </span>
        </div>

        {jobs.length === 0 ? (
          <div className="volunteer-empty">
            <span>🚲</span>
            <h3>No assigned jobs yet</h3>
            <p>Claim an available pickup to get started.</p>
          </div>
        ) : (
          <div className="volunteer-jobs-list">
            {jobs.map((job) => (
              <article
                className="volunteer-job-card"
                key={job.jobId}
              >
                <div className="job-card-heading">
                  <div>
                    <h3>{job.siteName}</h3>
                    <p>
                      {job.pickupArea} → {job.siteArea}
                    </p>
                  </div>

                  <span
                    className={`job-state ${job.state.toLowerCase()}`}
                  >
                    {job.state.replaceAll('_', ' ')}
                  </span>
                </div>

                <div className="job-card-details">
                  <span>
                    <strong>{job.plates}</strong> plates
                  </span>

                  <span>
                    Food safety: <strong>{job.verdict}</strong>
                  </span>

                  <span>
                    Safe until:{' '}
                    <strong>
                      {new Date(job.safeUntil).toLocaleString()}
                    </strong>
                  </span>
                </div>

                {job.state === 'ASSIGNED' && (
                  <button
                    className="volunteer-secondary-button"
                    onClick={() => void releaseJob(job.jobId)}
                    disabled={busy === job.jobId}
                  >
                    Release job
                  </button>
                )}

                {job.state === 'PICKED_UP' && (
                  <button
                    className="volunteer-primary-button"
                    onClick={() => void startTrip(job.jobId)}
                    disabled={busy === job.jobId}
                  >
                    {busy === job.jobId
                      ? 'Starting...'
                      : 'Start delivery trip'}
                  </button>
                )}

                {job.state === 'HANDED_OVER' && (
                  <p className="job-next-step">
                    Handover submitted. Waiting for delivery confirmation.
                  </p>
                )}

                {job.state === 'DELIVERED' && (
                  <p className="job-complete">
                    ✓ Delivery completed
                  </p>
                )}
              </article>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}
