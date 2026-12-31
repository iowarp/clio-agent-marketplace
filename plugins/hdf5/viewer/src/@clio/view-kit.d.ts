/** What this page uses of CLIO's view kit, which CLIO serves beside it. */
export type Json = null | boolean | number | string | Json[] | { [key: string]: Json };

export class ViewRequestError extends Error {
  readonly reason: string;
}

export interface Control {
  id: string;
  label: string;
  icon?: string;
}

export interface Controls {
  buttons?: (Control & { pressed?: boolean })[];
  modes?: { id: string; label: string; value: string; options: Control[] }[];
  facts?: { text: string }[];
  exports?: { id: string; label: string; description?: string }[];
  contents?: boolean;
}

export interface Context {
  readonly locale: string;
  readonly theme: { mode: 'light' | 'dark'; variables: Record<string, string> };
  readonly locator?: string;
  readonly memory?: Json;
  readonly settings?: Json;
}

export interface Handlers {
  control?: (used: { id: string; value?: string }) => void;
  focus?: (locator: string) => boolean;
  export?: (id: string) => Promise<{ name: string; mimeType: string; bytes: ArrayBuffer }>;
  contents?: () => Promise<string>;
  fileChanged?: () => void;
  context?: (context: Context) => void;
}

export interface View {
  readonly context: Context;
  readonly file: { name: string; size: number } | undefined;
  ready(): void;
  data(
    name: string,
    args: { [key: string]: Json },
    options?: { signal?: AbortSignal; progress?: (at: { message?: string }) => void },
  ): Promise<{ value?: Json; bytes?: ArrayBuffer; start?: number; size?: number }>;
  read(start: number, length: number): Promise<{ bytes: ArrayBuffer }>;
  controls(controls: Controls): Promise<void>;
  state(lines: string[]): Promise<void>;
  selection(picked: { label: string; locator: string; text: string } | null): Promise<void>;
  remember(value: Json, options?: { everywhere?: boolean }): Promise<void>;
  unsupported(message: string): Promise<void>;
}

export function connect(handlers?: Handlers): Promise<View>;
