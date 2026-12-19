import { useEffect } from 'react';
import type { RealtimeClient } from '../../lib/realtime';

/** Refresh when any of these Jobs changes or posts a position (`job.changed`, D64). */
export function useWatchJobs(jobIds: string[], client: RealtimeClient, refresh: () => Promise<void> | void): void {
  const key = [...jobIds].sort().join(',');
  useEffect(() => {
    if (!key) return;
    const offs = key.split(',').map((jobId) => client.subscribe({ jobId }, () => void refresh()));
    return () => offs.forEach((off) => off());
  }, [key, client, refresh]);
}
