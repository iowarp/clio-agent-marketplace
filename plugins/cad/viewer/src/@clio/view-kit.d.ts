/** What this page uses of CLIO's view kit, which CLIO serves beside it. */
export type Json = null | boolean | number | string | Json[] | { [key: string]: Json };

export interface Control {
  id: string;
  label: string;
  icon?: string;
}

export interface Controls {
  buttons?: (Control & { pressed?: boolean })[];
  menu?: (Control & { checked?: boolean })[];
  facts?: { text: string }[];
  exports?: { id: string; label: string; description?: string }[];
  /** The person has edits that are not saved. */
  unsaved?: boolean;
}

export interface FileFacts {
  name: string;
  size: number;
  version: string;
}

export interface EditedFile {
  target: { kind: 'open' } | { kind: 'companion'; name: string };
  bytes: ArrayBuffer;
  version?: string;
}

export interface Context {
  readonly locale: string;
  readonly memory?: Json;
  readonly settings?: Json;
}

export interface Picture {
  image: ArrayBuffer;
  width: number;
  height: number;
  scale: number;
}

export interface Handlers {
  control?: (used: { id: string; value?: string }) => void;
  focus?: (locator: string) => boolean;
  look?: (asked: { maxSide: number; scale: number }) => Promise<Picture>;
  export?: (id: string) => Promise<{ name: string; mimeType: string; bytes: ArrayBuffer }>;
  fileChanged?: () => void;
  context?: (context: Context) => void;
}

export interface View {
  readonly context: Context;
  readonly file: FileFacts | undefined;
  readonly companions: readonly FileFacts[];
  offers(request: 'clio/file/propose'): boolean;
  ready(): void;
  data<T = Json>(
    name: string,
    args?: { [name: string]: Json },
    options?: { signal?: AbortSignal; progress?: (at: { message?: string }) => void },
  ): Promise<{ value?: T; bytes?: ArrayBuffer }>;
  propose(
    files: EditedFile[],
    summary: string,
    options?: { signal?: AbortSignal },
  ): Promise<{ state: 'saved' | 'discarded' | 'failed'; files: FileFacts[]; message: string }>;
  readAll(): Promise<ArrayBuffer>;
  controls(controls: Controls): Promise<void>;
  state(lines: string[]): Promise<void>;
  selection(picked: { label: string; locator: string; text: string } | null): Promise<void>;
  remember(value: Json, options?: { everywhere?: boolean }): Promise<void>;
  unsupported(message: string): Promise<void>;
}

export function connect(handlers?: Handlers): Promise<View>;
export function drawView(
  root: HTMLElement,
  asked: { maxSide: number; scale: number },
): Promise<Picture>;
export function prefersReducedMotion(): boolean;
