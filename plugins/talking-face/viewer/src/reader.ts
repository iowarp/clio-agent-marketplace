/**
 * What of the agent's text is read aloud, a whole sentence at a time.
 *
 * The text is Markdown. Prose, headings and the items of a list are read; an item is a sentence,
 * with its number when it has one. Code blocks, tables, block formulas and rules are left out, of
 * a link its words are read, and of a bare address the name of its host.
 */

/** Ends a block that is not read: its fence, or the end of a block formula. */
type Closes = (line: string) => boolean;

const FENCE = /^\s*(`{3,}|~{3,})/u;
const TABLE = /^\s*\|/u;
const RULE = /^\s*(?:[-*_=]\s*){3,}$|^[\s|:-]*-{2,}[\s|:-]*$/u;
/** A quote, heading, list or task mark at the start of a line; the number of a list is kept. */
const MARK = /^\s*(?:>\s*)*(?:#{1,6}\s+|[-*+•]\s+(?:\[[ xX]\]\s+)?|(\d{1,3})[.)]\s+)?/u;
/** The start of a line that may still become a mark, a fence, a table or a rule. */
const UNSURE = /^\s*(?:>\s*)*(?:[`~]{0,3}|\$|\\|[#*+_=•-]+|\d{1,3}[.)]?|[-*+•]\s+\[[ xX]?\]?)\s*$/u;
/** Where a full stop ends no sentence: code, the address of a link, a bare address. */
const OPAQUE = /`[^`]*`?|(?<=\])\([^)]*\)?|https?:\/\/[^\s<>)]*[^\s<>).,;:!?]/gu;

/** What closes the block a line opens, when it opens one that is not read. */
function opens(line: string): Closes | undefined {
  const fence = FENCE.exec(line)?.[1];
  if (fence)
    return (next) => next.trim().startsWith(fence) && !next.trim().replaceAll(fence[0]!, '');
  const formula = /^\s*(\$\$|\\\[)/u.exec(line)?.[1];
  if (!formula) return undefined;
  const end = formula === '$$' ? '$$' : '\\]';
  const rest = line.trim().slice(2);
  return rest.includes(end) ? () => true : (next) => next.includes(end);
}

const sentences = new Intl.Segmenter(undefined, { granularity: 'sentence' });

/** The lengths of the sentences of `text`, each with the space after it. */
function lengths(text: string): number[] {
  const plain = text.replace(OPAQUE, (whole) => 'x'.repeat(whole.length));
  return [...sentences.segment(plain)].map(({ segment }) => segment.length);
}

/** The name of an address's host, which is all of it that is worth hearing. */
const hostOf = (address: string) =>
  URL.canParse(address) ? new URL(address).hostname.replace(/^www\./u, '') : '';

/** The words of a sentence of Markdown; nothing when it has none. */
function spoken(markdown: string): string {
  const text = markdown
    .replace(/<!--.*?-->|<\/?[a-z][^>]*>/giu, ' ')
    .replace(/!\[([^\]]*)\]\([^)]*\)/gu, '$1')
    .replace(/\[\^[^\]]*\]/gu, '')
    .replace(/\[([^\]]*)\](?:\([^)]*\)|\[[^\]]*\])/gu, '$1')
    .replace(/https?:\/\/[^\s<>)]*[^\s<>).,;:!?]/gu, hostOf)
    .replace(/(?<![\p{L}\p{N}])(?:\*{1,3}|_{1,3}|~~)(?=\S)|(?<=\S)(?:\*{1,3}|_{1,3}|~~)(?![\p{L}\p{N}])|\*\*/gu, '')
    .replace(/\$(?=\S)([^$]+)(?<=\S)\$(?!\d)/gu, '$1')
    .replace(/`+|\\[()]/gu, '')
    .replace(/\\([\\`*_{}[\]()#+.!|~$>-])/gu, '$1')
    .replace(/[\p{Extended_Pictographic}\u200D\uFE0F]/gu, (sign) => (/[©®™]/u.test(sign) ? sign : ''))
    .replace(/\s+/gu, ' ')
    .trim();
  return /[\p{L}\p{N}]/u.test(text) ? text : '';
}

export class Reader {
  private text = '';
  /** What was read, or left out, up to here. */
  private at = 0;
  private closes: Closes | undefined;
  /** The number of a list's item, until its first sentence is read. */
  private number = '';

  /**
   * The sentences that are whole now and were not the last time.
   *
   * @param text All of the text so far.
   * @param ended Nothing more comes, so its last words are a sentence too.
   */
  take(text: string, ended: boolean): string[] {
    if (!text.startsWith(this.text.slice(0, this.at))) this.revised(text);
    this.text = text;
    const found: string[] = [];
    while (this.at < text.length) {
      const end = text.indexOf('\n', this.at);
      const whole = end !== -1 || ended;
      const line = text.slice(this.at, end === -1 ? text.length : end);
      if (!this.line(line, whole, found)) break;
      this.at += line.length + (end === -1 ? 0 : 1);
    }
    return found;
  }

  /** Goes through a line, or as much of it as is certain. `false`: more of it has to come. */
  private line(line: string, whole: boolean, found: string[]): boolean {
    const starts = this.at === 0 || this.text[this.at - 1] === '\n';
    if (this.closes) {
      if (whole && this.closes(line)) this.closes = undefined;
      return whole;
    }
    if (!starts) return this.prose(line, whole, found);
    if (!whole && (UNSURE.test(line) || FENCE.test(line) || TABLE.test(line))) return false;
    if ((this.closes = opens(line))) return this.opened(line, whole);
    if (TABLE.test(line) || RULE.test(line)) return whole;
    const [mark, number] = MARK.exec(line)!;
    this.number = number ? `${number}: ` : '';
    this.at += mark.length;
    const goes = this.prose(line.slice(mark.length), whole, found);
    this.at -= goes ? mark.length : 0;
    return goes;
  }

  /** The line that opens a block. Of a formula on one line, it closes it too. */
  private opened(line: string, whole: boolean): boolean {
    if (!whole) {
      this.closes = undefined;
      return false;
    }
    if (!FENCE.test(line) && this.closes?.('')) this.closes = undefined;
    return true;
  }

  private prose(line: string, whole: boolean, found: string[]): boolean {
    const parts = lengths(line);
    if (!whole) parts.pop();
    let from = 0;
    for (const length of parts) {
      const words = spoken(line.slice(from, from + length));
      from += length;
      if (!words) continue;
      // The end of a line is the end of a sentence, for the voice too.
      const closed = /[.!?…:;,。！？：；、]["'”’»)\]]*$/u.test(words);
      found.push(`${this.number}${words}${closed ? '' : '.'}`);
      this.number = '';
    }
    if (!whole) this.at += from;
    return whole;
  }

  /** What it read is another text now, as when a behavior changed the answer: goes on where
   * the two part. */
  private revised(text: string): void {
    let same = 0;
    while (same < this.at && this.text[same] === text[same]) same += 1;
    this.at = same;
    this.number = '';
    this.closes = undefined;
    for (const line of text.slice(0, same).split('\n').slice(0, -1))
      if (!this.closes) this.closes = opens(line);
      else if (this.closes(line)) this.closes = undefined;
  }
}
