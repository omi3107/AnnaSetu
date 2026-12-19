
import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router';
import { ArrowLeft, ArrowRight, MapPin, ShieldCheck } from 'lucide-react';

import { useAuth, useServices } from '../../app/providers/AppProviders';
import { Button, Card, InputField } from '../../components/ui';
import { ErrorBanner, LoadingState, toFriendlyErrorMessage } from '../../components/common';
import type { DonorType, PickupAddress, TermsDocument } from '../../types';
import './donor-registration.css';

const DONOR_TYPES: { value: DonorType; label: string }[] = [
  { value: 'CATERER', label: 'Caterer' },
  { value: 'VENUE', label: 'Venue / Banquet Hall' },
  { value: 'FUNCTION_ORGANIZER', label: 'Function Organizer' },
  { value: 'RELIGIOUS_PLACE', label: 'Religious Place' },
  { value: 'PARTY_ORGANIZER', label: 'Party Organizer' },
  { value: 'RESTAURANT_HOTEL', label: 'Restaurant / Hotel' },
];

export function DonorRegistration({ onBack }: { onBack: () => void }) {
  const services = useServices();
  const { refreshUser, switchRole } = useAuth();
  const navigate = useNavigate();

  const [terms, setTerms] = useState<TermsDocument | null>(null);
  const [termsLoading, setTermsLoading] = useState(true);
  const [donorType, setDonorType] = useState<DonorType>('CATERER');
  const [businessName, setBusinessName] = useState('');
  const [fssaiNumber, setFssaiNumber] = useState('');
  const [catererName, setCatererName] = useState('');
  const [catererFssai, setCatererFssai] = useState('');
  const [address, setAddress] = useState('');
  const [area, setArea] = useState('');
  const [city, setCity] = useState('');
  const [location, setLocation] = useState<{ lat: number; lng: number } | null>(null);
  const [termsAccepted, setTermsAccepted] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(false);
  const [locationLoading, setLocationLoading] = useState(false);

  const isReligiousPlace = donorType === 'RELIGIOUS_PLACE';
  const isFunctionOrganizer = donorType === 'FUNCTION_ORGANIZER';

  useEffect(() => {
    let active = true;

    services.auth.getCurrentTerms()
      .then((result) => {
        if (active) setTerms(result);
      })
      .catch((err) => {
        if (active) setError(toFriendlyErrorMessage(err, 'Could not load registration terms.'));
      })
      .finally(() => {
        if (active) setTermsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [services]);

  const useCurrentLocation = () => {
    if (!navigator.geolocation) {
      setError('Location is not supported by this browser. Please try another browser.');
      return;
    }

    setLocationLoading(true);
    setError(null);

    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLocation({
          lat: position.coords.latitude,
          lng: position.coords.longitude,
        });
        setLocationLoading(false);
      },
      () => {
        setError('Could not get your location. Allow location permission and try again.');
        setLocationLoading(false);
      },
      { enableHighAccuracy: true, timeout: 10000 },
    );
  };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    const ownFssai = fssaiNumber.trim();
    const licensedFssai = catererFssai.trim();

    if (isFunctionOrganizer && (!catererName.trim() || !/^[12]\d{13}$/.test(licensedFssai))) {
      setError('Function Organizers must provide a licensed caterer name and a valid 14-digit FSSAI number.');
      return;
    }

    if (!isFunctionOrganizer && !isReligiousPlace && !/^[12]\d{13}$/.test(ownFssai)) {
      setError('Enter a valid 14-digit FSSAI number starting with 1 or 2.');
      return;
    }

    if (isReligiousPlace && ownFssai && !/^[12]\d{13}$/.test(ownFssai)) {
      setError('If you provide an FSSAI number, it must contain 14 digits and start with 1 or 2.');
      return;
    }

    if (!location) {
      setError('Please capture your pickup location before registering.');
      return;
    }

    if (!terms || !termsAccepted) {
      setError('Please read and accept the registration terms.');
      return;
    }

    const pickupAddress: PickupAddress = {
      text: address.trim(),
      area: area.trim(),
      city: city.trim(),
      lat: location.lat,
      lng: location.lng,
    };

    setLoading(true);

    try {
      await services.auth.acceptTerms(terms.version);

      const result = await services.auth.signUpDonor({
        donorType,
        businessName: businessName.trim(),
        ...(isFunctionOrganizer
          ? {
              licensedCaterer: {
                name: catererName.trim(),
                fssaiNumber: licensedFssai,
              },
            }
          : ownFssai
            ? { fssaiNumber: ownFssai }
            : {}),
        pickupAddress,
        termsVersion: terms.version,
      });

      await refreshUser();
      switchRole({
        role: 'DONOR',
        scopeId: result.donor.donorId,
      });

      navigate('/list');
    } catch (err) {
      setError(toFriendlyErrorMessage(err, 'Registration could not be completed. Please try again.'));
    } finally {
      setLoading(false);
    }
  };

  if (termsLoading) {
    return (
  <div className="donor-registration">
    <LoadingState count={2} />
    <p>Preparing registration...</p>
  </div>
);
  }

  return (
    <main className="donor-registration">
      <div className="donor-registration__top">
        <button type="button" className="donor-registration__back" onClick={onBack}>
          <ArrowLeft size={17} /> Back
        </button>
        <span className="donor-registration__step">DONOR ONBOARDING · STEP 1</span>
      </div>

      <Card className="donor-registration__card">
        <div className="donor-registration__heading">
          <span className="donor-registration__eyebrow">JOIN THE FOOD RESCUE NETWORK</span>
          <h1>Become a food donor</h1>
          <p>Tell us about your kitchen or organization so surplus food can reach nearby communities.</p>
        </div>

        <ErrorBanner error={error} />

        <form onSubmit={submit} className="donor-registration__form">
          <section className="donor-registration__section">
            <h2>01. Business details</h2>

            <label className="donor-registration__field">
              <span>Donor type</span>
              <select
                value={donorType}
                onChange={(event) => setDonorType(event.target.value as DonorType)}
              >
                {DONOR_TYPES.map((item) => (
                  <option key={item.value} value={item.value}>{item.label}</option>
                ))}
              </select>
            </label>

            <InputField
              label="Business / organization name"
              placeholder="Enter the name"
              value={businessName}
              onChange={(event) => setBusinessName(event.target.value)}
              required
            />

            {isFunctionOrganizer ? (
              <div className="donor-registration__conditional">
                <p>Function Organizers must name their licensed caterer.</p>
                <InputField
                  label="Licensed caterer name"
                  placeholder="Caterer / kitchen name"
                  value={catererName}
                  onChange={(event) => setCatererName(event.target.value)}
                  required
                />
                <InputField
                  label="Caterer's FSSAI licence number"
                  placeholder="14-digit FSSAI number"
                  value={catererFssai}
                  onChange={(event) => setCatererFssai(event.target.value.replace(/\D/g, '').slice(0, 14))}
                  required
                />
              </div>
            ) : (
              <InputField
                label={isReligiousPlace ? 'FSSAI number (optional)' : 'FSSAI licence number'}
                placeholder={isReligiousPlace ? 'Enter if available' : '14-digit FSSAI number'}
                value={fssaiNumber}
                onChange={(event) => setFssaiNumber(event.target.value.replace(/\D/g, '').slice(0, 14))}
                required={!isReligiousPlace}
                hint={isReligiousPlace ? 'Religious places may register without their own FSSAI number.' : 'Must be 14 digits and start with 1 or 2.'}
              />
            )}
          </section>

          <section className="donor-registration__section">
            <h2>02. Pickup location</h2>
            <InputField
              label="Full pickup address"
              placeholder="Building, street, landmark"
              value={address}
              onChange={(event) => setAddress(event.target.value)}
              required
            />
            <div className="donor-registration__grid">
              <InputField
                label="Area / locality"
                placeholder="e.g. Vashi"
                value={area}
                onChange={(event) => setArea(event.target.value)}
                required
              />
              <InputField
                label="City"
                placeholder="e.g. Navi Mumbai"
                value={city}
                onChange={(event) => setCity(event.target.value)}
                required
              />
            </div>

            <div className="donor-registration__location">
              <div>
                <strong><MapPin size={17} /> Map location</strong>
                <span>
                  {location
                    ? `Location captured (${location.lat.toFixed(5)}, ${location.lng.toFixed(5)})`
                    : 'Capture your location to help match nearby sites.'}
                </span>
              </div>
              <Button type="button" variant="outline" onClick={useCurrentLocation} loading={locationLoading}>
                Use my location
              </Button>
            </div>
          </section>

          <section className="donor-registration__section">
            <h2>03. Terms and responsibilities</h2>
            {terms ? (
              <div className="donor-registration__terms">
                <strong>{terms.title}</strong>
                {terms.clauses.map((clause, index) => (
                  <p key={index}>{index + 1}. {clause}</p>
                ))}
                <small>Terms version: {terms.version}</small>
              </div>
            ) : (
              <p className="donor-registration__terms-error">Registration terms could not be loaded. Please refresh and try again.</p>
            )}

            <label className="donor-registration__checkbox">
              <input
                type="checkbox"
                checked={termsAccepted}
                onChange={(event) => setTermsAccepted(event.target.checked)}
                disabled={!terms}
              />
              <span>I have read and agree to the terms and food safety responsibilities.</span>
            </label>
          </section>

          <div className="donor-registration__submit">
            <p><ShieldCheck size={16} /> Your information is used for food rescue coordination.</p>
            <Button type="submit" size="lg" loading={loading} disabled={!terms || !termsAccepted}>
              Complete registration <ArrowRight size={18} />
            </Button>
          </div>
        </form>
      </Card>
    </main>
  );
}