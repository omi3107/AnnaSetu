
import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router';
import {
  ArrowRight, Clock3, Heart, Leaf, Plus, RefreshCw,
  Utensils, PackageCheck, MapPin,
} from 'lucide-react';

import { useAuth, useServices } from '../../app/providers/AppProviders';
import { Button, Card } from '../../components/ui';
import { ErrorBanner, LoadingState } from '../../components/common';
import type { Listing } from '../../types';
import './donor-dashboard.css';

const statusLabels: Record<string, string> = {
  DRAFT: 'Draft',
  OPEN: 'Finding a shelter',
  PARTLY_MATCHED: 'Partially matched',
  MATCHED: 'Matched',
  CLOSED: 'Closed',
  WITHDRAWN: 'Withdrawn',
};

const verdictLabels: Record<string, string> = {
  SAFE: 'Safe',
  CAUTION: 'Caution',
  UNSAFE: 'Unsafe',
  UNKNOWN: 'Pending review',
};

export function DonorDashboard() {
  const services = useServices();
  const { user } = useAuth();
  const navigate = useNavigate();

  const [listings, setListings] = useState<Listing[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);

  const loadListings = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      const result = await services.listings.listOwn();
      setListings(result.items);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [services]);

  useEffect(() => {
    void loadListings();
  }, [loadListings]);

  const activeListings = listings.filter((item) =>
    ['DRAFT', 'OPEN', 'PARTLY_MATCHED', 'MATCHED'].includes(item.state),
  );

  const completedShares = listings.flatMap((item) =>
    item.shares.filter((share) => share.state === 'COMPLETED'),
  );

  const totalPlates = listings.reduce(
    (sum, item) => sum + item.plates,
    0,
  );

  const mealsRescued = completedShares.reduce(
    (sum, share) => sum + share.platesAccepted,
    0,
  );

  const donorName = user?.name?.split(' ')[0] || 'there';

  return (
    <main className="donor-dashboard">
      <section className="donor-dashboard__welcome">
        <div>
          <span className="donor-dashboard__eyebrow">DONOR DASHBOARD</span>
          <h1>Good to see you, {donorName}!</h1>
          <p>Your surplus food can make someone's day better.</p>
        </div>

        <Button onClick={() => navigate('/list')}>
          <Plus size={18} /> List food
        </Button>
      </section>

      <section className="donor-dashboard__stats">
        <Card>
          <div className="donor-dashboard__stat-icon green">
            <Utensils size={21} />
          </div>
          <span>Total plates listed</span>
          <strong>{totalPlates.toLocaleString('en-IN')}</strong>
        </Card>

        <Card>
          <div className="donor-dashboard__stat-icon orange">
            <Heart size={21} />
          </div>
          <span>Meals rescued</span>
          <strong>{mealsRescued.toLocaleString('en-IN')}</strong>
        </Card>

        <Card>
          <div className="donor-dashboard__stat-icon purple">
            <PackageCheck size={21} />
          </div>
          <span>Active listings</span>
          <strong>{activeListings.length}</strong>
        </Card>

        <Card>
          <div className="donor-dashboard__stat-icon green">
            <Leaf size={21} />
          </div>
          <span>Completed shares</span>
          <strong>{completedShares.length}</strong>
        </Card>
      </section>

      <section className="donor-dashboard__section">
        <div className="donor-dashboard__section-heading">
          <div>
            <h2>Your food listings</h2>
            <p>Track your shared food from listing to delivery.</p>
          </div>

          <button
            className="donor-dashboard__refresh"
            onClick={() => void loadListings()}
            aria-label="Refresh listings"
          >
            <RefreshCw size={17} />
          </button>
        </div>

        {loading ? (
          <LoadingState count={3} />
        ) : error ? (
          <ErrorBanner
            error={error}
            onRetry={() => void loadListings()}
          />
        ) : listings.length === 0 ? (
          <Card className="donor-dashboard__empty">
            <div className="donor-dashboard__empty-icon">
              <Utensils size={30} />
            </div>
            <h3>Your first food share starts here</h3>
            <p>
              Have extra food after an event? List it on AnnaSetu
              and help connect it with people who need it.
            </p>
            <Button onClick={() => navigate('/list')}>
              List your first food share <ArrowRight size={17} />
            </Button>
          </Card>
        ) : (
          <div className="donor-dashboard__listing-grid">
            {listings.map((listing) => (
              <Card key={listing.listingId}>
                <div className="donor-dashboard__listing-top">
                  <span
                    className={`donor-dashboard__status status-${listing.state.toLowerCase()}`}
                  >
                    {statusLabels[listing.state] || listing.state}
                  </span>

                  <span
                    className={`donor-dashboard__verdict verdict-${listing.verdict.toLowerCase()}`}
                  >
                    {verdictLabels[listing.verdict] || listing.verdict}
                  </span>
                </div>

                <h3>
                  {listing.dishes.length
                    ? listing.dishes.map((dish) => dish.name).join(', ')
                    : 'Food share draft'}
                </h3>

                <div className="donor-dashboard__listing-details">
                  <span>
                    <Utensils size={15} /> {listing.plates} plates
                  </span>
                  <span>
                    <MapPin size={15} /> {listing.pickupAddress.area},{' '}
                    {listing.pickupAddress.city}
                  </span>
                  <span>
                    <Clock3 size={15} />
                    {new Date(listing.createdAt).toLocaleDateString('en-IN')}
                  </span>
                </div>

                <div className="donor-dashboard__listing-bottom">
                  <span>
                    {listing.shares.length}{' '}
                    {listing.shares.length === 1 ? 'share' : 'shares'}
                  </span>
                  <span>
                    Safe until{' '}
                    {new Date(listing.safeUntil).toLocaleTimeString('en-IN', {
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </span>
                </div>
              </Card>
            ))}
          </div>
        )}
      </section>

      <section className="donor-dashboard__tip">
        <div><Heart size={22} /></div>
        <p>
          <strong>Every meal matters.</strong>
          Food that might go to waste can become someone's next meal.
        </p>
        <Button variant="outline" onClick={() => navigate('/impact')}>
          View impact <ArrowRight size={16} />
        </Button>
      </section>
    </main>
  );
}
