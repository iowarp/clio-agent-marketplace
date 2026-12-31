import { LANGUAGES } from './languages';

/**
 * What the page says, in the person's language. The English is in the code; `languages.ts` has the
 * others by it.
 */
let language = 'en';

export function speak(locale: string): void {
  language = locale;
}

/** A sentence, with what stands in braces filled in: `say('Up to {time}', { time })`. */
export function say(english: string, values: Record<string, string> = {}): string {
  const said = LANGUAGES[language.split('-')[0]!]?.[english] ?? english;
  return said.replace(/\{(\w+)\}/gu, (whole, name: string) => values[name] ?? whole);
}

/** A length of time in words: "5 minutes", "1 minute 30 seconds". */
export function lasting(seconds: number): string {
  const parts = [
    [Math.floor(seconds / 60), 'minute'],
    [seconds % 60, 'second'],
  ] as const;
  return parts
    .filter(([number]) => number > 0)
    .map(([number, unit]) =>
      new Intl.NumberFormat(language, { style: 'unit', unit, unitDisplay: 'long' }).format(number),
    )
    .join(' ');
}

/** A time as a clock shows it: "1:05". */
export function clock(seconds: number): string {
  const whole = Math.floor(seconds);
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`;
}
