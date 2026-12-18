import { useSyncExternalStore } from 'react';
import { tokens } from './tokens';

const query = `(min-width: ${tokens.breakpoint.desktop}px)`;

function subscribe(onChange: () => void): () => void {
  const mql = window.matchMedia(query);
  mql.addEventListener('change', onChange);
  return () => mql.removeEventListener('change', onChange);
}

const getSnapshot = () => window.matchMedia(query).matches;

/** True when the viewport is wide enough for the desktop (Untitled UI) shell. */
export function useIsDesktop(): boolean {
  return useSyncExternalStore(subscribe, getSnapshot, () => false);
}
