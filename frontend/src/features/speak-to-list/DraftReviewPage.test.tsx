import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { ForbiddenError, NotFoundError, ValidationError } from '../../lib/api';
import { DonorApiContext, type DonorApi } from '../accounts-roles';
import type { Assessment } from '../food-safety';
import { DraftReviewPage } from './DraftReviewPage';
import { ListingsApiContext, type ListingsApi } from './listingsApi';
import { SpeakToListPage } from './SpeakToListPage';
import type { DraftReview, Listing } from './types';

const SAFE: Assessment = {
  verdict: 'SAFE',
  reasons: [],
  safeUntil: '2026-12-18T14:00:00+00:00',
  setBy: 'RULES',
  expired: false,
  rulesVersion: 'safety_rules_v1',
};

function listing(over: Partial<Listing> = {}): Listing {
  return {
    listingId: 'L1',
    state: 'DRAFT',
    photoKeys: [],
    dishes: [],
    pickupAddress: { text: '12 Main Rd', lat: 28.6, lng: 77.2, area: 'Rohini', city: 'Delhi' },
    pickupWindow: { start: '2026-12-18T10:00:00+00:00', end: '2026-12-18T11:00:00+00:00' },
    ...over,
  };
}

function review(over: Partial<DraftReview> = {}): DraftReview {
  return {
    listing: listing(),
    preview: null,
    problems: [
      { field: 'photos', code: 'PHOTO_REQUIRED' },
      { field: 'dishes', code: 'DISH_REQUIRED' },
    ],
    ...over,
  };
}

const READY = review({
  listing: listing({
    photoKeys: ['photos/L1/a.jpg'],
    plates: 40,
    dishes: [{ dishId: 'D1', name: 'Dal', foodCategories: ['DAL'], allergens: [], indivisible: false }],
  }),
  preview: SAFE,
  problems: [],
});

function fakeApi(over: Partial<ListingsApi> = {}): ListingsApi {
  return {
    create: vi.fn(async () => listing({ listingId: 'L2' })),
    get: vi.fn(async () => review()),
    patch: vi.fn(async () => review()),
    confirm: vi.fn(async () => ({ ...listing({ state: 'OPEN' }), assessment: SAFE }) as Listing),
    uploadPhoto: vi.fn(async () => 'photos/L1/new.jpg'),
    turn: vi.fn(async () => ({ intake: { status: 'PROCESSING' as const, round: 0, turns: [] } })),
    skip: vi.fn(async () => ({ intake: { status: 'REVIEW' as const, round: 0, turns: [] } })),
    uploadAudio: vi.fn(async () => 'audio/L1/a.webm'),
    ...over,
  };
}

function renderAt(path: string, api: ListingsApi) {
  const router = createMemoryRouter(
    [
      { path: '/list', element: <SpeakToListPage /> },
      { path: '/list/:listingId', element: <DraftReviewPage /> },
    ],
    { initialEntries: [path] },
  );
  render(
    <ListingsApiContext.Provider value={api}>
      <RouterProvider router={router} />
    </ListingsApiContext.Provider>,
  );
  return router;
}

beforeEach(async () => {
  await changeLanguage('en');
});

it('"Fill in myself" creates a draft and opens the review form', async () => {
  const api = fakeApi();
  const router = renderAt('/list', api);
  await userEvent.click(screen.getByRole('button', { name: 'Fill in myself' }));
  await waitFor(() => expect(router.state.location.pathname).toBe('/list/L2'));
});

it('new draft: shows problems, worst-case gaps, and Confirm disabled', async () => {
  renderAt('/list/L1', fakeApi());
  expect((await screen.findAllByText('Add at least one photo.')).length).toBe(2); // inline + list
  expect(screen.getAllByText('Add at least one dish.').length).toBeGreaterThan(0);
  expect(screen.getByText("Not known: we'll assume it was cooked 2 h before listing.")).toBeInTheDocument();
  expect(screen.getByText("Not known: we'll assume room temperature.")).toBeInTheDocument();
  expect(screen.getByText('12 Main Rd')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Confirm listing' })).toBeDisabled();
});

it('autosaves an edit and shows the saving state', async () => {
  const api = fakeApi();
  renderAt('/list/L1', api);
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText('Plates'), '40');
  expect(screen.getByRole('status')).toHaveTextContent('Saving…');
  await waitFor(() => expect(api.patch).toHaveBeenCalledWith('L1', { plates: 40 }), { timeout: 2000 });
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Saved'));
});

it('adds a photo: compress + upload, then saves the key', async () => {
  const api = fakeApi();
  renderAt('/list/L1', api);
  const input = (await screen.findByText('Add photos')).querySelector('input') as HTMLInputElement;
  const file = new File(['x'], 'food.jpg', { type: 'image/jpeg' });
  await userEvent.upload(input, file);
  await waitFor(() => expect(api.patch).toHaveBeenCalledWith('L1', { photoKeys: ['photos/L1/new.jpg'] }));
  expect(api.uploadPhoto).toHaveBeenCalledWith('L1', file);
});

it('shows a field error from the server inline', async () => {
  const err = new ValidationError({
    status: 400,
    code: 'VALIDATION_FAILED',
    message: 'x',
    details: { fields: [{ field: 'cookedAt', code: 'IN_FUTURE' }] },
  });
  const api = fakeApi({ patch: vi.fn(async () => Promise.reject(err)) });
  renderAt('/list/L1', api);
  await userEvent.click(await screen.findByLabelText('Not sure'));
  expect(await screen.findByText('Cooked time cannot be in the future.')).toBeInTheDocument();
  expect(screen.getByRole('status')).toHaveTextContent("Couldn't save");
});

it('asks for a licensed caterer when the rules need one', async () => {
  const api = fakeApi({
    get: vi.fn(async () => review({ problems: [{ field: 'catererLicence', code: 'LICENSED_CATERER_REQUIRED' }] })),
  });
  renderAt('/list/L1', api);
  expect(await screen.findByLabelText('Caterer FSSAI number')).toBeInTheDocument();
  expect(screen.getAllByText("Add your licensed caterer's name and FSSAI number.").length).toBeGreaterThan(0);
});

it('ready draft: Confirm opens the Decision sheet and shows the confirmed screen', async () => {
  const api = fakeApi({ get: vi.fn(async () => READY) });
  renderAt('/list/L1', api);
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: 'Confirm listing' }));
  await user.click(screen.getByRole('button', { name: 'I accept' }));
  expect(api.confirm).toHaveBeenCalledWith('L1', { decision: 'ACCEPT' });
  expect(await screen.findByText('Food listed')).toBeInTheDocument();
  expect(screen.getByText('Finding Sites…')).toBeInTheDocument();
});

it('new terms: accept them, then confirm again', async () => {
  const stale = new ForbiddenError({ status: 403, code: 'TERMS_UPDATE_REQUIRED', message: 'x' });
  const confirm = vi
    .fn()
    .mockRejectedValueOnce(stale)
    .mockResolvedValueOnce({ ...listing({ state: 'OPEN' }), assessment: SAFE });
  const donorApi = {
    terms: vi.fn(async () => ({ version: 'terms_v2', text: { en: ['New rule.'] } })),
    acceptTerms: vi.fn(async () => ({ termsVersion: 'terms_v2' })),
  } as unknown as DonorApi;
  const api = fakeApi({ get: vi.fn(async () => READY), confirm });
  const router = createMemoryRouter([{ path: '/list/:listingId', element: <DraftReviewPage /> }], {
    initialEntries: ['/list/L1'],
  });
  render(
    <DonorApiContext.Provider value={donorApi}>
      <ListingsApiContext.Provider value={api}>
        <RouterProvider router={router} />
      </ListingsApiContext.Provider>
    </DonorApiContext.Provider>,
  );
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: 'Confirm listing' }));
  await user.click(screen.getByRole('button', { name: 'I accept' }));
  expect(await screen.findByText('New rule.')).toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'I agree' }));
  expect(donorApi.acceptTerms).toHaveBeenCalledWith('terms_v2');
  await user.click(screen.getByRole('button', { name: 'Confirm listing' }));
  await user.click(screen.getByRole('button', { name: 'I accept' }));
  expect(await screen.findByText('Food listed')).toBeInTheDocument();
});

it('expired draft says so and can start again', async () => {
  const expired = new NotFoundError({ status: 404, code: 'DRAFT_EXPIRED', message: 'x' });
  const api = fakeApi({ get: vi.fn(async () => Promise.reject(expired)) });
  const router = renderAt('/list/L1', api);
  expect(await screen.findByText('This draft expired')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Start again' }));
  await waitFor(() => expect(router.state.location.pathname).toBe('/list/L2'));
});

// --- Speak-to-List capture and Follow-ups (speak-to-list 03–05) ---

const ASKING = {
  status: 'ASKING' as const,
  round: 1,
  turns: [{ at: 'x', text: 'dal', transcript: '40 kilo dal' }],
  question: { text: 'What time was it cooked?', round: 1, audioUrl: 'https://media/tts.mp3' },
};

class FakeRecorder {
  static instances: FakeRecorder[] = [];
  state = 'inactive';
  mimeType = 'audio/webm';
  ondataavailable: ((e: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;
  constructor() {
    FakeRecorder.instances.push(this);
  }
  start() {
    this.state = 'recording';
  }
  stop() {
    this.state = 'inactive';
    this.ondataavailable?.({ data: new Blob(['x'], { type: 'audio/webm' }) });
    this.onstop?.();
  }
}

class FakeSpeech {
  static last: FakeSpeech | null = null;
  lang = '';
  continuous = false;
  interimResults = false;
  onresult: ((e: unknown) => void) | null = null;
  onerror: ((e: { error: string }) => void) | null = null;
  onend: (() => void) | null = null;
  constructor() {
    FakeSpeech.last = this;
  }
  start() {}
  stop() {
    this.onend?.();
  }
  hear(text: string, isFinal: boolean) {
    this.onresult?.({ resultIndex: 0, results: [{ isFinal, 0: { transcript: text } }] });
  }
}

beforeEach(() => {
  vi.stubGlobal('webkitSpeechRecognition', FakeSpeech);
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

function withMic(allow: boolean) {
  vi.stubEnv('VITE_VOICE_UPLOAD', 'on'); // audio upload path (D111 flag)
  const getUserMedia = allow
    ? vi.fn(async () => ({ getTracks: () => [{ stop: vi.fn() }] }))
    : vi.fn(async () => Promise.reject(new Error('denied')));
  Object.defineProperty(navigator, 'mediaDevices', { value: { getUserMedia }, configurable: true });
  vi.stubGlobal('MediaRecorder', FakeRecorder);
}

beforeAll(() => {
  window.HTMLMediaElement.prototype.play = vi.fn(async () => undefined);
});

it('typed Turn: shows the Follow-up, then opens the form when done', async () => {
  const get = vi
    .fn()
    .mockResolvedValueOnce(review({ listing: listing({ listingId: 'L2', intake: ASKING }) }))
    .mockResolvedValue(review({ listing: listing({ listingId: 'L2', intake: { status: 'REVIEW', round: 1, turns: [] } }) }));
  const api = fakeApi({ get });
  const router = renderAt('/list', api);
  await userEvent.click(screen.getByRole('button', { name: 'Type instead' }));
  await userEvent.type(screen.getByLabelText('What food do you have?'), '40 kilo dal');
  await userEvent.click(screen.getByRole('button', { name: 'Send' }));
  expect(api.turn).toHaveBeenCalledWith('L2', { text: '40 kilo dal' });
  expect(await screen.findByText('What time was it cooked?', {}, { timeout: 4000 })).toBeInTheDocument();
  expect(screen.getByText('Question 1 of 5')).toBeInTheDocument();
  expect(screen.getByText(/40 kilo dal/)).toBeInTheDocument(); // transcript shown

  await userEvent.type(screen.getByLabelText('Your answer'), '8 baje');
  await userEvent.click(screen.getByRole('button', { name: 'Send' }));
  await waitFor(() => expect(router.state.location.pathname).toBe('/list/L2'), { timeout: 4000 });
});

it('Skip opens the form at once', async () => {
  const get = vi.fn().mockResolvedValue(review({ listing: listing({ listingId: 'L2', intake: ASKING }) }));
  const api = fakeApi({ get });
  const router = renderAt('/list', api);
  await userEvent.click(screen.getByRole('button', { name: 'Type instead' }));
  await userEvent.type(screen.getByLabelText('What food do you have?'), 'dal');
  await userEvent.click(screen.getByRole('button', { name: 'Send' }));
  await userEvent.click(await screen.findByRole('button', { name: 'Skip to the form' }, { timeout: 4000 }));
  expect(api.skip).toHaveBeenCalledWith('L2');
  await waitFor(() => expect(router.state.location.pathname).toBe('/list/L2'));
});

it('autoplay blocked shows a play button', async () => {
  window.HTMLMediaElement.prototype.play = vi.fn(() => Promise.reject(new Error('blocked')));
  const get = vi.fn().mockResolvedValue(review({ listing: listing({ listingId: 'L2', intake: ASKING }) }));
  renderAt('/list', fakeApi({ get }));
  await userEvent.click(screen.getByRole('button', { name: 'Type instead' }));
  await userEvent.type(screen.getByLabelText('What food do you have?'), 'dal');
  await userEvent.click(screen.getByRole('button', { name: 'Send' }));
  expect(await screen.findByRole('button', { name: '▶ Play question' }, { timeout: 4000 })).toBeInTheDocument();
  window.HTMLMediaElement.prototype.play = vi.fn(async () => undefined);
});

it('mic denied: explains and offers typing', async () => {
  withMic(false);
  renderAt('/list', fakeApi());
  await userEvent.click(screen.getByRole('button', { name: '🎤 Speak' }));
  expect(await screen.findByText(/Microphone is blocked/)).toBeInTheDocument();
  expect(screen.getByLabelText('What food do you have?')).toBeInTheDocument();
});

it('records, uploads on stop and sends the audio key', async () => {
  withMic(true);
  const api = fakeApi();
  renderAt('/list', api);
  await userEvent.click(screen.getByRole('button', { name: '🎤 Speak' }));
  expect(await screen.findByText(/Recording 0:00 \/ 2:00/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Stop and send' }));
  await waitFor(() => expect(api.turn).toHaveBeenCalledWith('L2', { audioKey: 'audio/L1/a.webm' }));
  expect(api.uploadAudio).toHaveBeenCalledTimes(1);
});

it('upload failure keeps the recording and retries', async () => {
  withMic(true);
  const uploadAudio = vi.fn().mockRejectedValueOnce(new Error('offline')).mockResolvedValue('audio/L2/a.webm');
  const api = fakeApi({ uploadAudio });
  renderAt('/list', api);
  await userEvent.click(screen.getByRole('button', { name: '🎤 Speak' }));
  await userEvent.click(await screen.findByRole('button', { name: 'Stop and send' }));
  expect(await screen.findByText(/Couldn't upload/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
  await waitFor(() => expect(api.turn).toHaveBeenCalledWith('L2', { audioKey: 'audio/L2/a.webm' }));
  expect(uploadAudio.mock.calls[1]?.[1]).toBe(uploadAudio.mock.calls[0]?.[1]); // same Blob
});

it('review form marks low-confidence AI fields "Please check"', async () => {
  const flaggedDraft = review({
    listing: listing({ holdingState: 'HOT', fieldSources: { holdingState: 'AI' }, intake: { status: 'REVIEW', round: 0, turns: [], flagged: ['holdingState'] } }),
  });
  renderAt('/list/L1', fakeApi({ get: vi.fn(async () => flaggedDraft) }));
  expect(await screen.findByText('Please check')).toBeInTheDocument();
});

it('shows a sound level and lets the Donor cancel an upload', async () => {
  withMic(true);
  let release: (v: string) => void = () => undefined;
  const uploadAudio = vi.fn(() => new Promise<string>((r) => (release = r)));
  const api = fakeApi({ uploadAudio });
  renderAt('/list', api);
  await userEvent.click(screen.getByRole('button', { name: '🎤 Speak' }));
  expect(await screen.findByRole('meter', { name: 'Sound level' })).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Stop and send' }));
  await userEvent.click(await screen.findByRole('button', { name: 'Cancel' }));
  release('audio/L2/a.webm');
  expect(await screen.findByRole('button', { name: '🎤 Speak' })).toBeInTheDocument();
  expect(api.turn).not.toHaveBeenCalled();
});

it('adds photos on the capture screen and saves them on the draft', async () => {
  URL.createObjectURL = vi.fn(() => 'blob:photo');
  const api = fakeApi();
  renderAt('/list', api);
  expect(screen.getByText('A photo is needed before you confirm.')).toBeInTheDocument();
  const file = new File(['x'], 'food.jpg', { type: 'image/jpeg' });
  await userEvent.upload(screen.getByLabelText('📷 Add photo'), file);
  await waitFor(() => expect(api.patch).toHaveBeenCalledWith('L2', { photoKeys: ['photos/L1/new.jpg'] }));
  expect(await screen.findByText('Photos (1 of 5)')).toBeInTheDocument();
});

it('error: Try again resends the same words', async () => {
  const get = vi.fn().mockResolvedValue(
    review({ listing: listing({ listingId: 'L2', intake: { status: 'ERROR', round: 0, turns: [], error: { stage: 'EXTRACTING' } } }) }),
  );
  const api = fakeApi({ get });
  renderAt('/list', api);
  await userEvent.click(screen.getByRole('button', { name: 'Type instead' }));
  await userEvent.type(screen.getByLabelText('What food do you have?'), 'dal');
  await userEvent.click(screen.getByRole('button', { name: 'Send' }));
  await userEvent.click(await screen.findByRole('button', { name: 'Try again' }, { timeout: 4000 }));
  expect(api.turn).toHaveBeenLastCalledWith('L2', { text: 'dal' });
  expect(api.turn).toHaveBeenCalledTimes(2);
});

// --- Browser speech-to-text (D111) ---

it('speech: shows words as heard, then sends them as a text Turn in Hindi', async () => {
  await changeLanguage('hi');
  const api = fakeApi();
  renderAt('/list', api);
  await userEvent.click(screen.getByRole('button', { name: '🎤 बोलिए' }));
  expect(FakeSpeech.last?.lang).toBe('hi-IN');
  act(() => FakeSpeech.last?.hear('40 kilo dal', false));
  expect(await screen.findByText('40 kilo dal')).toBeInTheDocument();
  act(() => FakeSpeech.last?.hear('40 kilo dal chawal', true));
  await userEvent.click(screen.getByRole('button', { name: 'रोकें और भेजें' }));
  await waitFor(() => expect(api.turn).toHaveBeenCalledWith('L2', { text: '40 kilo dal chawal' }));
  expect(api.uploadAudio).not.toHaveBeenCalled();
});

it('speech: mic denied shows the message and typing box', async () => {
  renderAt('/list', fakeApi());
  await userEvent.click(screen.getByRole('button', { name: '🎤 Speak' }));
  act(() => {
    FakeSpeech.last?.onerror?.({ error: 'not-allowed' });
    FakeSpeech.last?.onend?.();
  });
  expect(await screen.findByText(/Microphone is blocked/)).toBeInTheDocument();
  expect(screen.getByLabelText('What food do you have?')).toBeInTheDocument();
});

it('speech: browser without Web Speech offers typing only', async () => {
  vi.stubGlobal('webkitSpeechRecognition', undefined);
  renderAt('/list', fakeApi());
  expect(screen.getByText(/Voice input isn't available/)).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: '🎤 Speak' })).not.toBeInTheDocument();
  expect(screen.getByLabelText('What food do you have?')).toBeInTheDocument();
});
