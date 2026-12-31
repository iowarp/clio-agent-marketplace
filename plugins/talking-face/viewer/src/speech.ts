/**
 * The sentences on their way to the face.
 *
 * It has them a few seconds ahead of the voice and no more, so that what is not wanted any longer
 * is dropped here. Anam says nothing of how far the voice is; that is reckoned from the words.
 */

/** What a talk stream of Anam's SDK is to this page. */
interface TalkStream {
  streamMessageChunk(text: string, endOfSpeech: boolean): Promise<void>;
  endMessage(): Promise<void>;
  isActive(): boolean;
  getCorrelationId(): string;
}

/** What this page needs of a client of Anam's SDK to speak. */
export interface Talker {
  createTalkMessageStream(): TalkStream;
  interruptPersona(): void;
}

/** Anam closes a stream after 15 seconds without words. This closes it before. */
const STREAM_SECONDS = 12;
/** How far ahead of the voice the words are. */
const AHEAD_SECONDS = 3;
/** The longest piece given at once, spoken: the next one then comes while the stream is open. */
const PIECE_SECONDS = 10;
const LETTERS_A_SECOND = 15;
const SIGNS_A_SECOND = 5;
/** What an interruption takes to arrive, on another way than the words. */
const HUSH_SECONDS = 0.4;

const now = () => performance.now() / 1000;

/** A sign of Chinese, Japanese or Korean, which says as much as three letters. */
const SIGN = /[\p{sc=Han}\p{sc=Hiragana}\p{sc=Katakana}\p{sc=Hangul}]/gu;

/** How long a text takes to say. */
function seconds(text: string): number {
  const signs = text.match(SIGN)?.length ?? 0;
  return (text.length - signs) / LETTERS_A_SECOND + signs / SIGNS_A_SECOND;
}

/** A long sentence in pieces, cut after a comma where there is one, else between two words. */
function* pieces(sentence: string): Generator<string> {
  let rest = sentence;
  while (seconds(rest) > PIECE_SECONDS) {
    const most = Math.floor((rest.length * PIECE_SECONDS) / seconds(rest));
    const head = rest.slice(0, most);
    const comma = 1 + Math.max(...[', ', '; ', ': ', '、', '，', '；'].map((mark) => head.lastIndexOf(mark)));
    const cut = comma > most / 3 ? comma : head.lastIndexOf(' ') + 1 || most;
    yield rest.slice(0, cut).trim();
    rest = rest.slice(cut).trim();
  }
  if (rest) yield rest;
}

interface Piece {
  text: string;
  thought: boolean;
}

export class Speech {
  private talker: Talker | undefined;
  private waiting: Piece[] = [];
  private stream: TalkStream | undefined;
  private last: Piece | undefined;
  /** When the voice has said all it was given, on this page's clock. */
  private until = 0;
  private over = false;
  private next: ReturnType<typeof setTimeout> | undefined;
  private closing: ReturnType<typeof setTimeout> | undefined;

  /** @param saying What the face was given to say just now; empty when it falls silent. */
  constructor(private readonly saying: (text: string) => void) {}

  /** The face is there, and speaks what waited for it; without one, nothing waits any more. */
  through(talker: Talker | undefined): void {
    this.clear();
    if (!talker) this.waiting = [];
    this.talker = talker;
    this.pump();
  }

  say(sentences: readonly string[], thought = false): void {
    if (!sentences.length) return;
    this.over = false;
    for (const sentence of sentences)
      for (const text of pieces(sentence)) this.waiting.push({ text, thought });
    this.pump();
  }

  /** The answer has begun: the thinking that was not said yet stays unsaid. */
  forgetThoughts(): void {
    this.waiting = this.waiting.filter(({ thought }) => !thought);
  }

  /** The answer is whole: once its words are given, nothing more comes in this stream. */
  finish(): void {
    this.over = true;
    this.pump();
  }

  /** Falls silent at once, and forgets what waited. */
  hush(): void {
    const speaks = this.until > now() || this.stream;
    this.waiting = [];
    if (!speaks) return;
    this.clear();
    this.until = now() + HUSH_SECONDS;
    this.talker?.interruptPersona();
    this.saying('');
  }

  /** Anam did not get what it was given last: that is said again, in another stream. */
  lost(correlationId: string): void {
    if (this.stream?.getCorrelationId() !== correlationId || !this.last) return;
    this.waiting.unshift(this.last);
    this.clear();
    this.pump();
  }

  /** It says something, or has something to say. */
  get speaks(): boolean {
    return this.waiting.length > 0 || this.until > now();
  }

  private clear(): void {
    clearTimeout(this.next);
    clearTimeout(this.closing);
    this.stream = undefined;
    this.last = undefined;
    this.until = 0;
  }

  /** Gives the voice what it needs next, and comes back when it needs more. */
  private pump(): void {
    clearTimeout(this.next);
    const { talker } = this;
    if (!talker) return;
    while (this.waiting.length) {
      if (!this.stream?.isActive()) this.stream = undefined;
      // Another stream waits for the voice to end the one before.
      const wait = this.until - now() - (this.stream ? AHEAD_SECONDS : 0);
      if (wait > 0) {
        this.next = setTimeout(() => this.pump(), wait * 1000);
        return;
      }
      this.give(talker, this.waiting.shift()!);
    }
    if (this.over) this.close();
  }

  private give(talker: Talker, piece: Piece): void {
    const stream = (this.stream ??= talker.createTalkMessageStream());
    this.last = piece;
    this.until = Math.max(this.until, now()) + seconds(piece.text);
    this.saying(piece.text);
    clearTimeout(this.closing);
    this.closing = setTimeout(() => this.close(), STREAM_SECONDS * 1000);
    stream
      .streamMessageChunk(`${piece.text} `, false)
      .catch((error: unknown) => console.warn('The face did not take a sentence:', error));
  }

  private close(): void {
    clearTimeout(this.closing);
    const { stream } = this;
    this.stream = undefined;
    if (stream?.isActive())
      stream.endMessage().catch((error: unknown) => console.warn('A stream did not end:', error));
  }
}
