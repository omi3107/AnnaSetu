import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';

/**
 * Loads MapLibre and points it at its worker file.
 * MapLibre 6 looks for `maplibre-gl-worker.mjs` next to its own chunk, but the Vite build does not
 * copy it there, so on Amplify the request fell through to index.html and no map tiles were drawn.
 * Importing the worker with `?url` makes Vite emit it as a hashed asset we can hand to MapLibre.
 */
export async function loadMaplibre() {
  const maplibre = await import('maplibre-gl');
  try {
    maplibre.setWorkerUrl(workerUrl);
  } catch {
    // Test mocks of maplibre-gl don't provide setWorkerUrl; real maps always do.
  }
  return maplibre;
}
