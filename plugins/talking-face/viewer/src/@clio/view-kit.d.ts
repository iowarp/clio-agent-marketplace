/** What this page uses of CLIO's view kit, which CLIO serves beside it. */
export type Json = null | boolean | number | string | Json[] | { [key: string]: Json };

export interface Context {
  readonly locale: string;
  readonly settings?: Json;
  readonly enlarged: boolean;
}

export interface Answer {
  id: string;
  text: string;
  thinking: string;
  ended: boolean;
}

type ListenOutcome = 'sent' | 'drafted' | 'nothing' | 'discarded';

export interface View {
  readonly context: Context;
  ready(): void;
  data<Value>(name: string, args?: Record<string, Json>): Promise<{ value: Value }>;
  follow<Value>(
    name: string,
    args: Record<string, Json>,
    changed: (result: { value: Value }) => void,
    failed?: (error: Error) => void,
  ): () => void;
  followAnswer(
    changed: (answer: Answer) => void,
    options?: { thinking?: boolean; failed?: (error: Error) => void },
  ): () => void;
  enlarge(enlarged: boolean): Promise<boolean>;
  state(lines: string[]): Promise<void>;
  remember(value: Json, options?: { everywhere?: boolean }): Promise<void>;
}

export function connect(handlers?: { context?: (context: Context) => void }): Promise<View>;
export function talkButton(
  view: View,
  on: {
    words: { talk: string; done: string };
    start: () => void;
    heard: (outcome: ListenOutcome) => void;
    failed: (message: string) => void;
  },
): HTMLButtonElement;
