/** What this page uses of CLIO's view kit, which CLIO serves beside it. */
export type Json = null | boolean | number | string | Json[] | { [key: string]: Json };

export interface Controls {
  facts?: { text: string }[];
  /** The page gives its text for Copy. */
  contents?: boolean;
}

export interface Context {
  readonly locale: string;
  /** What to show first. */
  readonly locator?: string;
  readonly memory?: Json;
}

export interface Picture {
  image: ArrayBuffer;
  width: number;
  height: number;
  scale: number;
}

export type OpenTarget =
  | { kind: 'file'; path: string }
  | { kind: 'artifact'; id: string }
  | { kind: 'question'; id: string; conversation?: string }
  /** With `call`, at that call of it. */
  | { kind: 'conversation'; id: string; call?: string };

export interface Handlers {
  focus?: (locator: string) => boolean;
  contents?: () => string;
  look?: (asked: { maxSide: number; scale: number }) => Promise<Picture>;
  context?: (context: Context) => void;
}

export interface DataResult {
  readonly value: Json;
}

export interface ToolResult {
  isError?: boolean;
  structuredContent?: unknown;
}

export interface View {
  readonly context: Context;
  ready(): void;
  /** Whether CLIO answers a request here. Tools are off in an exported conversation. */
  offers(request: string): boolean;
  data(name: string, args?: { [key: string]: Json }): Promise<DataResult>;
  follow(
    name: string,
    args: { [key: string]: Json },
    changed: (result: DataResult) => void,
    failed?: (error: Error) => void,
  ): () => void;
  callTool(name: string, args?: { [key: string]: Json }): Promise<ToolResult>;
  controls(controls: Controls): Promise<void>;
  state(lines: string[]): Promise<void>;
  selection(picked: { label: string; locator: string; text: string } | null): Promise<void>;
  remember(value: Json): Promise<void>;
  open(target: OpenTarget): Promise<void>;
}

export function connect(handlers?: Handlers): Promise<View>;
export function drawView(
  root: HTMLElement,
  asked: { maxSide: number; scale: number },
): Promise<Picture>;
