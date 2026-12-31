import { LANGUAGES } from './languages';

/**
 * What the page says, in the person's language. The English is in the code; `languages.ts` has the
 * others by it.
 */
let language = 'en';

export function speak(locale: string): void {
  language = locale;
}

const known = (english: string) => LANGUAGES[language.split('-')[0]!]?.[english];

const filled = (text: string, values: Record<string, string | number>) =>
  text.replace(/\{(\w+)\}/gu, (whole, name: string) => String(values[name] ?? whole));

/** A sentence, with what stands in braces filled in: `say('Hide {name}', { name })`. */
export function say(english: string, values: Record<string, string | number> = {}): string {
  const said = known(english);
  return filled(typeof said === 'string' ? said : english, values);
}

/** How many there are, `#` being the number: `count(2, '# part', '# parts')`. */
export function count(number: number, one: string, other: string): string {
  const said = known(one);
  const forms = typeof said === 'object' ? said : { one, other };
  const form = new Intl.PluralRules(language).select(number) === 'one' ? forms.one : undefined;
  return (form ?? forms.other).replace('#', new Intl.NumberFormat(language).format(number));
}
