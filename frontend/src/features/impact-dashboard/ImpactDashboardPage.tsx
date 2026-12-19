
import { useCallback, useEffect, useState } from 'react';
import { useServices } from '../../app/providers/AppProviders';
import type { ImpactSummary } from '../../types/domain';
import './impact-dashboard.css';

export function ImpactDashboardPage() {
  const services = useServices();

  const [data, setData] = useState<ImpactSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadImpact = useCallback(async () => {
    try {
      setLoading(true);
      setError('');

      const result = await services.impact.getPublicSummary({
        city: 'delhi',
        period: 'WINTER',
      });

      setData(result);
    } catch {
      setError('Unable to load impact statistics. Please try again.');
    } finally {
      setLoading(false);
    }
  }, [services]);

  useEffect(() => {
    void loadImpact();
  }, [loadImpact]);

  // Keep the Impact heading visible while data is loading.
  if (loading) {
    return (
      <main className="impact-page">
        <h1>Impact</h1>
        <p>Loading community impact...</p>
      </main>
    );
  }

  if (error || !data) {
    return (
      <main className="impact-page">
        <h1>Impact</h1>
        <p>{error || 'Impact information is unavailable.'}</p>
        <button
          className="impact-refresh"
          onClick={() => void loadImpact()}
        >
          Try again
        </button>
      </main>
    );
  }

  return (
    <main className="impact-page">
      <section className="impact-hero">
        <span className="impact-eyebrow">
          TOGETHER, WE MAKE A DIFFERENCE
        </span>

        <h1>Every meal saved is a life touched.</h1>

        <p>
          AnnaSetu connects surplus food with communities that need it.
          See the difference we are creating together.
        </p>

        <span className="impact-demo-badge">
          Community impact · {data.city}
        </span>
      </section>

      <section className="impact-stats">
        <article className="impact-stat">
          <span className="impact-icon">🍱</span>
          <strong>{data.mealsServed.toLocaleString('en-IN')}</strong>
          <h2>Meals served</h2>
          <p>Nutritious meals reaching people</p>
        </article>

        <article className="impact-stat">
          <span className="impact-icon">🌱</span>
          <strong>{data.estimatedKg.toLocaleString('en-IN')} kg</strong>
          <h2>Food rescued</h2>
          <p>Surplus food saved from waste</p>
        </article>

        <article className="impact-stat">
          <span className="impact-icon">🤝</span>
          <strong>{data.activeListingsCount.toLocaleString('en-IN')}</strong>
          <h2>Active food listings</h2>
          <p>Food listings available in the community</p>
        </article>
      </section>

      <section className="impact-safety">
        <span className="impact-icon">🛡️</span>
        <div>
          <h2>Food safety matters</h2>
          <strong>{data.percentWithinSafeTime}%</strong>
          <p>
            Deliveries completed within the safe time window.
          </p>
        </div>
      </section>

      <section className="impact-message">
        <div>
          <span className="impact-eyebrow">OUR MISSION</span>
          <h2>Good food belongs on a plate, not in a landfill.</h2>
          <p>
            From event organizers and caterers to volunteers and community
            shelters, every person in the AnnaSetu network plays a part.
          </p>
        </div>

        <div className="impact-illustration" aria-hidden="true">
          🥗
        </div>
      </section>

      <section className="impact-steps">
        <h2>How your impact happens</h2>

        <div className="impact-step-grid">
          <article>
            <span>01</span>
            <h3>Food shared</h3>
            <p>Donors list their surplus food.</p>
          </article>

          <article>
            <span>02</span>
            <h3>Safety checked</h3>
            <p>Food safety rules assess each listing.</p>
          </article>

          <article>
            <span>03</span>
            <h3>Community matched</h3>
            <p>Suitable shelters receive food offers.</p>
          </article>

          <article>
            <span>04</span>
            <h3>Meals delivered</h3>
            <p>Volunteers help deliver food safely.</p>
          </article>
        </div>
      </section>

      <footer className="impact-footer">
        <strong>AnnaSetu ❤️</strong>
        <p>Bridging surplus food and hungry communities.</p>

        <button
          className="impact-refresh"
          onClick={() => void loadImpact()}
        >
          ↻ Refresh statistics
        </button>
      </footer>
    </main>
  );
}
