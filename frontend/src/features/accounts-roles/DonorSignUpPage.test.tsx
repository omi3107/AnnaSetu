import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { ValidationError } from '../../lib/api';
import { fakeAuth, makeMe } from '../../test/fakeAuth';
import { AuthContext } from './AuthContext';
import { DonorApiContext, type DonorApi, type Place } from './donorApi';
import { DonorSignUpPage } from './DonorSignUpPage';

// MapLibre needs WebGL: a fake Map/Marker that records the drag handler.
const drag = vi.hoisted(() => ({ end: null as null | (() => void), at: { lat: 0, lng: 0 } }));
vi.mock('maplibre-gl', () => {
  class Marker {
    setLngLat() {
      return this;
    }
    addTo() {
      return this;
    }
    on(_: string, fn: () => void) {
      drag.end = fn;
    }
    getLngLat() {
      return drag.at;
    }
  }
  class Map {
    remove() {}
  }
  return { Map, Marker };
});

const ROHINI: Place = { text: 'Sector 7, Rohini, Delhi', lat: 28.7, lng: 77.1, area: 'Rohini', city: 'delhi' };

function fakeApi(over: Partial<DonorApi> = {}): DonorApi {
  return {
    terms: vi.fn(async () => ({ version: 'terms_v1', text: { en: ['This is a demo.'], hi: ['यह एक डेमो है।'] } })),
    searchPlaces: vi.fn(async () => [ROHINI]),
    reversePlace: vi.fn(async () => [ROHINI]),
    signUp: vi.fn(async () => ({
      donor: { donorId: 'd9', businessName: 'Sharma', termsVersion: 'terms_v1' },
      me: makeMe(),
    })),
    acceptTerms: vi.fn(async () => ({ termsVersion: 'terms_v1' })),
    ...over,
  };
}

function setup(api = fakeApi()) {
  const auth = fakeAuth({ me: makeMe({ roles: [] }), activeRole: null });
  render(
    <AuthContext.Provider value={auth}>
      <DonorApiContext.Provider value={api}>
        <MemoryRouter>
          <DonorSignUpPage />
        </MemoryRouter>
      </DonorApiContext.Provider>
    </AuthContext.Provider>,
  );
  return { api, auth, user: userEvent.setup() };
}

async function toAddress(user: ReturnType<typeof userEvent.setup>, type = 'Caterer') {
  await user.click(screen.getByRole('button', { name: type }));
  await user.type(screen.getByLabelText('Business name'), 'Sharma Caterers');
}

async function pickAddress(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText('Search your pickup address'), 'rohini');
  await user.click(screen.getByRole('button', { name: 'Search' }));
  await user.click(await screen.findByRole('button', { name: ROHINI.text }));
  await user.click(screen.getByRole('button', { name: 'Next' }));
}

beforeEach(async () => {
  await changeLanguage('en');
});

test('signs up a Caterer and switches to the new Donor role', async () => {
  const { api, auth, user } = setup();
  await toAddress(user);
  await user.type(screen.getByLabelText('FSSAI licence number'), '12345678901234');
  await user.click(screen.getByRole('button', { name: 'Next' }));
  await pickAddress(user);
  expect(await screen.findByText('This is a demo.')).toBeInTheDocument();
  await user.click(screen.getByLabelText('I agree'));
  await user.click(screen.getByRole('button', { name: 'Finish sign-up' }));
  expect(await screen.findByText(/You can list food now/)).toBeInTheDocument();
  expect(api.signUp).toHaveBeenCalledWith({
    donorType: 'CATERER',
    businessName: 'Sharma Caterers',
    fssaiNumber: '12345678901234',
    licensedCaterer: null,
    pickupAddress: ROHINI,
    termsVersion: 'terms_v1',
  });
  expect(auth.reloadMe).toHaveBeenCalled();
  expect(auth.switchRole).toHaveBeenCalledWith({ role: 'DONOR', scopeId: 'd9' });
  expect(screen.getByRole('link', { name: 'List food' })).toHaveAttribute('href', '/list');
});

test('bad licence shows the format hint and blocks Next', async () => {
  const { user } = setup();
  await toAddress(user);
  await user.type(screen.getByLabelText('FSSAI licence number'), '3234');
  expect(screen.getByText('14 digits, starts with 1 or 2')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled();
});

test('Function organizer must give a Licensed Caterer', async () => {
  const { user } = setup();
  await toAddress(user, 'Function organizer');
  expect(screen.queryByLabelText('FSSAI licence number')).not.toBeInTheDocument();
  await user.type(screen.getByLabelText('Caterer name'), 'Gupta');
  await user.type(screen.getByLabelText('Caterer FSSAI number'), '22345678901234');
  expect(screen.getByRole('button', { name: 'Next' })).toBeEnabled();
});

test('Religious place may switch to a Licensed Caterer', async () => {
  const { user } = setup();
  await toAddress(user, 'Religious place');
  await user.click(screen.getByLabelText('I use a Licensed Caterer'));
  expect(screen.getByLabelText('Caterer name')).toBeInTheDocument();
});

test('location denied leaves search only', async () => {
  Object.defineProperty(navigator, 'geolocation', {
    configurable: true,
    value: { getCurrentPosition: (_ok: unknown, fail: () => void) => fail() },
  });
  const { user } = setup();
  await toAddress(user);
  await user.type(screen.getByLabelText('FSSAI licence number'), '12345678901234');
  await user.click(screen.getByRole('button', { name: 'Next' }));
  await user.click(screen.getByRole('button', { name: 'Use my location' }));
  expect(screen.getByText(/Location is off/)).toBeInTheDocument();
  expect(screen.getByLabelText('Search your pickup address')).toBeInTheDocument();
});

test('a failed sign-up keeps the entered data and offers retry', async () => {
  const signUp = vi
    .fn()
    .mockRejectedValueOnce(
      new ValidationError({
        status: 400,
        code: 'VALIDATION_FAILED',
        message: 'Check',
        details: { fields: [{ field: 'fssaiNumber', code: 'FSSAI_FORMAT_INVALID' }] },
      }),
    )
    .mockResolvedValueOnce({ donor: { donorId: 'd9', businessName: 'S', termsVersion: 'terms_v1' }, me: makeMe() });
  const { user } = setup(fakeApi({ signUp }));
  await toAddress(user);
  await user.type(screen.getByLabelText('FSSAI licence number'), '12345678901234');
  await user.click(screen.getByRole('button', { name: 'Next' }));
  await pickAddress(user);
  await user.click(await screen.findByLabelText('I agree'));
  await user.click(screen.getByRole('button', { name: 'Finish sign-up' }));
  expect(await screen.findByRole('alert')).toHaveTextContent(/details are kept/);
  await user.click(screen.getByRole('button', { name: 'Finish sign-up' }));
  expect(await screen.findByText(/You can list food now/)).toBeInTheDocument();
  expect(signUp.mock.calls[1]?.[0]).toEqual(signUp.mock.calls[0]?.[0]);
});

test('dragging the pin moves the pickup point', async () => {
  const api = fakeApi();
  const { user } = setup(api);
  await toAddress(user);
  await user.type(screen.getByLabelText('FSSAI licence number'), '12345678901234');
  await user.click(screen.getByRole('button', { name: 'Next' }));
  await user.type(screen.getByLabelText('Search your pickup address'), 'rohini');
  await user.click(screen.getByRole('button', { name: 'Search' }));
  await user.click(await screen.findByRole('button', { name: ROHINI.text }));
  await waitFor(() => expect(drag.end).not.toBeNull());
  drag.at = { lat: 28.71, lng: 77.11 };
  await act(async () => drag.end?.());
  expect(api.reversePlace).toHaveBeenCalledWith(28.71, 77.11);
  await user.click(screen.getByRole('button', { name: 'Next' }));
  await user.click(await screen.findByLabelText('I agree'));
  await user.click(screen.getByRole('button', { name: 'Finish sign-up' }));
  await screen.findByText(/You can list food now/);
  expect(vi.mocked(api.signUp).mock.calls[0]?.[0].pickupAddress).toMatchObject({ lat: 28.71, lng: 77.11 });
});
