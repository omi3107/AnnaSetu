import { useContext, useEffect, useRef, useState } from 'react';
import { type Fix, type Job, JobsApiContext } from './jobsApi';

export const SEND_MS = 10_000; // about every 10 s (D89)

export type TrackingStatus = 'off' | 'on' | 'paused';

interface WakeLockLike {
  release(): Promise<void>;
}

/**
 * Shares the Volunteer's position while a leg is tracked (after Start trip, until
 * Hand-over). Keeps the screen awake; "paused" when GPS fails or the tab is hidden.
 */
export function useTracking(job: Job): TrackingStatus {
  const jobsApi = useContext(JobsApiContext);
  const tracked = job.leg !== null;
  const [status, setStatus] = useState<TrackingStatus>(tracked ? 'on' : 'off');
  const buffer = useRef<Fix[]>([]);

  useEffect(() => {
    if (!tracked) {
      setStatus('off');
      return;
    }
    const geo = typeof navigator !== 'undefined' ? navigator.geolocation : undefined;
    if (!geo) {
      setStatus('paused');
      return;
    }
    setStatus('on');
    let lock: WakeLockLike | null = null;
    const wake = (navigator as Navigator & { wakeLock?: { request(t: 'screen'): Promise<WakeLockLike> } }).wakeLock;
    const keepAwake = () => {
      wake?.request('screen').then(
        (l) => (lock = l),
        () => undefined,
      );
    };
    keepAwake();
    const watch = geo.watchPosition(
      (p) => {
        buffer.current.push({
          lat: p.coords.latitude,
          lng: p.coords.longitude,
          accuracyM: p.coords.accuracy,
          at: new Date(p.timestamp).toISOString(),
        });
        if (document.visibilityState === 'visible') setStatus('on');
      },
      () => setStatus('paused'),
      { enableHighAccuracy: true, maximumAge: 5_000 },
    );
    const onVisibility = () => {
      if (document.visibilityState === 'hidden') setStatus('paused');
      else keepAwake(); // the browser drops the Wake Lock when hidden
    };
    document.addEventListener('visibilitychange', onVisibility);
    const send = setInterval(() => {
      const batch = buffer.current.splice(0, 50);
      if (batch.length === 0) return;
      jobsApi.postPositions(job.jobId, batch).catch(() => {
        buffer.current.unshift(...batch.slice(-20)); // keep the newest for the next try
      });
    }, SEND_MS);
    return () => {
      geo.clearWatch(watch);
      clearInterval(send);
      document.removeEventListener('visibilitychange', onVisibility);
      void lock?.release().catch(() => undefined);
    };
  }, [tracked, job.jobId, jobsApi]);

  return status;
}
