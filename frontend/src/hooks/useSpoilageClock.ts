import { useEffect, useState } from 'react';

export interface SpoilageClockState {
  remainingMs: number;
  isExpired: boolean;
  urgency: 'normal' | 'half' | 'critical' | 'expired';
  formatted: string;
}

/**
 * Counts down locally from server `safeUntil` (and optional `assessedAt` for 50% threshold).
 * Does not poll the server per second (food-safety spec §Interactions).
 */
export function useSpoilageClock(safeUntilIso?: string, assessedAtIso?: string, stoppedAtIso?: string): SpoilageClockState {
  const [nowMs, setNowMs] = useState(() => Date.now());

  useEffect(() => {
    if (!safeUntilIso || stoppedAtIso) return;
    const timer = setInterval(() => setNowMs(Date.now()), 15_000);
    return () => clearInterval(timer);
  }, [safeUntilIso, stoppedAtIso]);

  if (!safeUntilIso) {
    return { remainingMs: 0, isExpired: false, urgency: 'normal', formatted: '--:--' };
  }

  const targetMs = new Date(safeUntilIso).getTime();
  const refMs = stoppedAtIso ? new Date(stoppedAtIso).getTime() : nowMs;
  const remainingMs = targetMs - refMs;

  if (remainingMs <= 0) {
    const overdueMin = Math.max(1, Math.floor(Math.abs(remainingMs) / 60_000));
    return {
      remainingMs,
      isExpired: true,
      urgency: 'expired',
      formatted: `${overdueMin}m`,
    };
  }

  const totalMinutes = Math.floor(remainingMs / 60_000);
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  const formatted = `${hours}h ${String(minutes).padStart(2, '0')}m`;

  let urgency: SpoilageClockState['urgency'] = 'normal';
  if (totalMinutes <= 15) {
    urgency = 'critical';
  } else if (assessedAtIso) {
    const totalWindow = targetMs - new Date(assessedAtIso).getTime();
    if (totalWindow > 0 && remainingMs <= totalWindow * 0.5) {
      urgency = 'half';
    }
  } else if (totalMinutes <= 60) {
    urgency = 'half';
  }

  return { remainingMs, isExpired: false, urgency, formatted };
}
