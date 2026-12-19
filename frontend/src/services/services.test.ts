import { createApiClient, session } from '../lib/api';
import { ActionRequiredError } from '../lib/api/errors';
import { createMockServices } from './adapters/mockServices';
import { createApiServices } from './api/apiServices';
import { ENDPOINTS } from './api/endpoints';

describe('service layer contracts and mock adapters', () => {
  it('completes auth, listing, offer accept, claim, and delivery in mock mode', async () => {
    const mock = createMockServices();
    const authRes = await mock.auth.verifyCode({ email: 'rajesh@annasetu.demo', code: '123456' });
    expect(authRes.user.memberships[0]?.role).toBe('DONOR');

    const draft = await mock.listings.createDraft();
    expect(draft.state).toBe('DRAFT');

    const patched = await mock.listings.patchListing(draft.listingId, {
      plates: 80,
      photoKeys: ['photos/test/1.jpg'],
      holdingState: 'HOT',
      dishes: [
        {
          name: 'Roti',
          foodCategories: ['ROTI_BREAD'],
          holdingState: 'HOT',
          diet: 'VEG',
          allergens: [],
          indivisible: false,
        },
      ],
    });
    expect(patched.verdict).toBe('SAFE');

    const confirmed = await mock.listings.confirmListing(draft.listingId, { decision: 'ACCEPT' });
    expect(confirmed.state).toBe('OPEN');
    expect(confirmed.shares).toHaveLength(1);
    const shareId = confirmed.shares[0]!.shareId;

    const accepted = await mock.offers.acceptShare(shareId, { decision: 'ACCEPT', plates: 80 });
    expect(accepted.state).toBe('ACCEPTED');

    const job = await mock.jobs.claimShare(shareId, { plates: 40 });
    expect(job.state).toBe('ASSIGNED');

    const beforeImpact = await mock.impact.getPublicSummary({ period: 'TODAY', city: 'delhi' });
    await mock.jobs.submitHandover(job.jobId, 'proof/handover.jpg');
    await mock.jobs.confirmDelivery(job.jobId, { decision: 'ACCEPT' });
    const afterImpact = await mock.impact.getPublicSummary({ period: 'TODAY', city: 'delhi' });

    expect(afterImpact.mealsServed).toBe(beforeImpact.mealsServed + 40);
  });

  it('requires explicit reason when confirming an Unsafe sample listing', async () => {
    const mock = createMockServices();
    await mock.auth.verifyCode({ email: 'rajesh@annasetu.demo', code: '123456' });
    const draft = await mock.listings.createDraft();
    const unsafeDraft = await mock.listings.patchListing(draft.listingId, {
      plates: 40,
      photoKeys: ['photos/test/cut.jpg'],
      dishes: [
        {
          name: 'Cut Fruit Bowl',
          foodCategories: ['CUT_FRUIT_SALAD'],
          holdingState: 'ROOM_TEMP',
          diet: 'VEG',
          allergens: [],
          indivisible: false,
        },
      ],
    });
    expect(unsafeDraft.verdict).toBe('UNSAFE');

    await expect(mock.listings.confirmListing(draft.listingId, { decision: 'ACCEPT' })).rejects.toBeInstanceOf(
      ActionRequiredError,
    );
  });

  it('wires ApiServices through ApiClient with expected endpoints and headers', async () => {
    const calls: Array<{ url: string; method: string; headers: Headers }> = [];
    const fakeFetch: typeof fetch = async (input, init) => {
      calls.push({
        url: String(input),
        method: init?.method ?? 'GET',
        headers: new Headers(init?.headers),
      });
      return new Response(JSON.stringify({ mealsServed: 100 }), { status: 200 });
    };

    session.setTokenProvider(async () => 'id-token-xyz');
    session.setActiveRole({ role: 'DONOR', scopeId: 'DON_1' });

    const client = createApiClient({
      baseUrl: 'https://api.example.com/v1',
      getToken: () => session.getToken(),
      getActiveRole: () => session.getActiveRole(),
      fetch: fakeFetch,
      newIdempotencyKey: () => 'idem-1',
    });
    const api = createApiServices(client);

    await api.impact.getPublicSummary({ period: 'TODAY', city: 'delhi' });
    await api.listings.createDraft();

    expect(calls[0]?.url).toContain(ENDPOINTS.impact.publicSummary);
    expect(calls[0]?.headers.get('Authorization')).toBeNull();
    expect(calls[1]?.url).toBe(`https://api.example.com/v1${ENDPOINTS.listings.root}`);
    expect(calls[1]?.headers.get('Authorization')).toBe('Bearer id-token-xyz');
    expect(calls[1]?.headers.get('X-Active-Role')).toBe('DONOR:DON_1');
    expect(calls[1]?.headers.get('Idempotency-Key')).toBe('idem-1');
  });
});
