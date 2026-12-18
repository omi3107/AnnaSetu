import type { TFunction } from 'i18next';
import type { Reason } from './types';

const IST = 'Asia/Kolkata';

function locale(lang: string): string {
  return lang.startsWith('hi') ? 'hi-IN' : 'en-IN';
}

/** Clock time in IST, 24 h (e.g. 19:00). Times are stored in UTC (data-model §1). */
export function formatTime(iso: string, lang: string): string {
  return new Intl.DateTimeFormat(locale(lang), {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: IST,
  }).format(new Date(iso));
}

/** Date and time in IST, for the FSSAI Label. */
export function formatDateTime(iso: string, lang: string): string {
  return new Intl.DateTimeFormat(locale(lang), {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: IST,
  }).format(new Date(iso));
}

/** A Reason `{code, params}` as text in the current language (D82). */
export function formatReason(t: TFunction, reason: Reason, lang: string): string {
  const p = reason.params ?? {};
  const params: Record<string, unknown> = { ...p };
  if (typeof p.assumedAt === 'string') params.time = formatTime(p.assumedAt, lang);
  if (Array.isArray(p.dishes)) params.dishes = p.dishes.join(', ');
  const key = `foodSafety.reason.${reason.code}`;
  return t(key as never, { ...params, defaultValue: reason.code }) as string;
}
