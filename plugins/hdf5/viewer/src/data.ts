import {
  AbortError,
  hasArrayShape,
  hasNumericType,
  type ExportFormat,
  type Fetcher,
  type GetExportURL,
} from '@h5web/app';
import { ViewRequestError, type View } from './@clio/view-kit.js';

type Options = Parameters<Fetcher>[2];

/** The plugin's functions that answer many objects at once, by h5grove's endpoint for one. */
const TOGETHER: Record<string, string> = { meta: 'objects', attr: 'attributes' };

const jsonOf = (bytes: ArrayBuffer) => JSON.parse(new TextDecoder().decode(bytes)) as unknown;
const bytesOf = (text: string) => new TextEncoder().encode(text).buffer as ArrayBuffer;

/** What went wrong in the function's own words, without CLIO's `values failed: CannotRead:`. */
export function reasonOf(error: unknown): string {
  const message = error instanceof Error ? error.message : String(error);
  return message.replace(/^\w+(?: failed: \w+)?: /u, '');
}

async function answered<T>(asked: Promise<T>): Promise<T> {
  try {
    return await asked;
  } catch (error) {
    // h5web expects its own AbortError back when it cancels a request.
    if (error instanceof ViewRequestError && error.reason === 'cancelled') throw new AbortError();
    throw new Error(reasonOf(error), { cause: error });
  }
}

/** One slice whole: the plugin gives it in parts, so that no message is large. */
export async function readValues(
  view: View,
  { path, selection, form }: { path: string; selection?: string; form: string },
  { abortSignal, onProgress }: NonNullable<Options> = {},
): Promise<ArrayBuffer> {
  let whole: Uint8Array | undefined;
  for (let start = 0; ; ) {
    const { bytes, size = 0 } = await answered(
      view.data(
        'values',
        { path, form, start, ...(selection ? { selection } : {}) },
        { signal: abortSignal },
      ),
    );
    if (!bytes) throw new Error('The plugin gave no values.');
    if (!whole && bytes.byteLength === size) return bytes;
    whole ??= new Uint8Array(size);
    whole.set(new Uint8Array(bytes), start);
    start += bytes.byteLength;
    onProgress?.(start / size);
    if (start >= size || !bytes.byteLength) return whole.buffer as ArrayBuffer;
  }
}

type Row = { value: unknown } | { error: string };

/** What one of the functions of {@link TOGETHER} says of some objects. */
export async function readObjects(
  view: View,
  name: string,
  paths: string[],
  progress?: (at: { message?: string }) => void,
): Promise<Row[]> {
  const { bytes } = await answered(view.data(name, { paths }, { progress }));
  if (!bytes) throw new Error(`The plugin gave no ${name}.`);
  return jsonOf(bytes) as Row[];
}

/**
 * Sends the requests of one moment together. h5web asks for each group of a list by itself, and a
 * file may have hundreds side by side.
 */
function batched(view: View, name: string): (path: string) => Promise<ArrayBuffer> {
  let waiting: { path: string; settle: (row: Promise<Row>) => void }[] = [];
  const send = () => {
    const now = waiting;
    waiting = [];
    const rows = readObjects(
      view,
      name,
      now.map(({ path }) => path),
    );
    now.forEach(({ settle }, index) => settle(rows.then((all) => all[index]!)));
  };
  return async (path) => {
    if (!waiting.length) setTimeout(send);
    const row = await new Promise<Row>((settle) => waiting.push({ path, settle }));
    if ('error' in row) throw new Error(row.error);
    return bytesOf(JSON.stringify(row.value));
  };
}

/**
 * h5web's requests to an h5grove server, answered by the plugin's data functions. `root` is what
 * the page has read of the root group already, for h5web's first request.
 */
export function fetcherOf(view: View, root: unknown): Fetcher {
  const facts = Object.fromEntries(
    Object.entries(TOGETHER).map(([endpoint, name]) => [endpoint, batched(view, name)]),
  );
  let known = root;
  return async (url, params, options = {}) => {
    const { path = '/', selection, format } = params;
    const endpoint = url.replace(/^.*\//u, '');
    if (known !== undefined && endpoint === 'meta' && path === '/') {
      const text = JSON.stringify(known);
      known = undefined;
      return bytesOf(text);
    }
    if (endpoint === 'paths') {
      const { bytes } = await answered(view.data('names', { path }));
      if (!bytes) throw new Error('The plugin gave no names.');
      return bytes;
    }
    const read = facts[endpoint];
    if (read) return read(path);
    return readValues(view, { path, selection, form: format ?? 'json' }, options);
  };
}

/** A format the open object can be saved in now. */
export interface Offer {
  format: ExportFormat;
  /** The dataset, and the slice of it when that is not all. */
  path: string;
  selection?: string;
  bytes: () => Promise<ArrayBuffer>;
}

/**
 * h5web asks where each format of a visualization is saved from while it draws its toolbar. A page
 * of a plugin saves nothing by itself: what h5web would offer goes to CLIO's Download menu
 * instead. `offered` hears the formats of one drawing together.
 */
export function exportsOf(view: View, offered: (offers: Offer[]) => void): GetExportURL {
  let drawing: Map<string, Offer> | undefined;
  return (format, dataset, selection, builtIn) => {
    if (!builtIn) {
      // Same offer as h5web's own: files of numeric arrays only.
      if (format !== 'npy' && format !== 'tiff') return undefined;
      if (!hasArrayShape(dataset) || !hasNumericType(dataset)) return undefined;
    }
    const { path } = dataset;
    const bytes = async () =>
      builtIn
        ? bytesOf(builtIn())
        : readValues(view, { path, selection, form: format });
    if (!drawing) {
      const all = (drawing = new Map<string, Offer>());
      queueMicrotask(() => {
        drawing = undefined;
        offered([...all.values()]);
      });
    }
    // Drawn twice in a row, the last says what is there.
    drawing.set(format, { format, path, selection, bytes });
    return async () => new Blob([await bytes()]);
  };
}
