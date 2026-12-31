import { useEffect, useState } from 'react';
import { language } from './words';

/** The language dates, numbers and lists are written in. */
export const formatLocale = (): string => language();

export function formatList(items: readonly string[], options: { and?: boolean } = {}): string {
  const type = options.and ? 'conjunction' : 'unit';
  return new Intl.ListFormat(language(), { type, style: 'long' }).format(items);
}

/** `1 min 12 s`, in the person's language. Unit of `ms`: milliseconds. */
export function formatDuration(ms: number, _style?: 'short'): string {
  const seconds = Math.max(0, Math.round(ms / 1000));
  const parts: [number, string][] = [
    [Math.floor(seconds / 3600), 'hour'],
    [Math.floor(seconds / 60) % 60, 'minute'],
    [seconds % 60, 'second'],
  ];
  const first = parts.findIndex(([value]) => value > 0);
  return parts
    .slice(first < 0 ? 2 : first, first < 0 ? 3 : first + 2)
    .map(([value, unit]) =>
      new Intl.NumberFormat(language(), { style: 'unit', unit, unitDisplay: 'short' }).format(value),
    )
    .join(' ');
}

/** The time now, once a second while `running`. */
export function useSharedNow(running: boolean): number {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [running]);
  return now;
}
