import { LANGUAGES } from './languages';

/**
 * What the page says, in the person's language. The English is in the code; `languages.ts` has the
 * others by it. The page's own code is loaded once the language is known, so a text may also be
 * made while a module loads.
 */
let spoken = 'en';

export function speak(locale: string): void {
  spoken = locale;
}
export const language = (): string => spoken;

type Values = Record<string, string | number | undefined>;

const known = (key: string) => LANGUAGES[spoken.split('-')[0]!]?.[key];

/** A sentence with what stands in braces filled in. `context` tells two uses of a word apart. */
export function say(english: string, values: Values = {}, context = ''): string {
  const said = known(context ? `${context}\u0004${english}` : english) ?? english;
  return said.replace(/\{(\w+)\}/gu, (whole, name: string) => String(values[name] ?? whole));
}

/** How many there are, `#` being the number: `plural(2, { one: '# idea', other: '# ideas' })`. */
export function plural(number: number, forms: { one: string; other: string }): string {
  const said = known(`${forms.one}\u0004${forms.other}`)?.split('\u0004');
  const one = new Intl.PluralRules(spoken).select(number) === 'one';
  const form = said ? (one ? said[0]! : said.at(-1)!) : one ? forms.one : forms.other;
  return form.replace('#', new Intl.NumberFormat(spoken).format(number));
}
