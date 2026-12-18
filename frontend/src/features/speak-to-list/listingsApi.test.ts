import { vi } from 'vitest';
import { createApiClient } from '../../lib/api';
import { createListingsApi } from './listingsApi';

it('uploads a compressed photo to the presigned URL and returns its key', async () => {
  const calls: { url: string; init?: RequestInit }[] = [];
  const apiFetch = vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, init });
    return new Response(JSON.stringify({ key: 'photos/L1/a.jpg', url: 'https://s3/put' }), { status: 201 });
  });
  const client = createApiClient({
    baseUrl: 'https://api/v1',
    getToken: () => 'tok',
    getActiveRole: () => ({ role: 'DONOR', scopeId: 'd1' }),
    fetch: apiFetch as unknown as typeof fetch,
  });
  const blob = new Blob(['small']);
  const put = vi.fn(async () => new Response(null, { status: 200 }));
  const listings = createListingsApi(client, { compress: async () => blob, fetch: put as unknown as typeof fetch });

  const key = await listings.uploadPhoto('L1', new File(['big'], 'a.jpg', { type: 'image/jpeg' }));

  expect(key).toBe('photos/L1/a.jpg');
  expect(JSON.parse(String(calls[0]?.init?.body))).toEqual({ kind: 'PHOTO', listingId: 'L1', contentType: 'image/jpeg' });
  expect(put).toHaveBeenCalledWith('https://s3/put', expect.objectContaining({ method: 'PUT', body: blob }));
});

it('fails when the PUT fails', async () => {
  const client = createApiClient({
    baseUrl: 'https://api/v1',
    getToken: () => 'tok',
    getActiveRole: () => null,
    fetch: (async () => new Response(JSON.stringify({ key: 'k', url: 'u' }), { status: 201 })) as unknown as typeof fetch,
  });
  const listings = createListingsApi(client, {
    compress: async () => new Blob(['x']),
    fetch: (async () => new Response(null, { status: 403 })) as unknown as typeof fetch,
  });
  await expect(listings.uploadPhoto('L1', new File(['x'], 'a.jpg'))).rejects.toThrow('Upload failed');
});
