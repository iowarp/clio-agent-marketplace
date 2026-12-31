import '@h5web/app/styles.css';
import './viewer.css';

import {
  App,
  EntityKind,
  H5GroveProvider,
  useDataContext,
  useEntity,
  type ProvidedEntity,
} from '@h5web/app';
import {
  Component,
  StrictMode,
  Suspense,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { createRoot } from 'react-dom/client';
import { connect, type Handlers, type Json, type View } from './@clio/view-kit.js';
import { exportsOf, fetcherOf, readObjects, readValues, reasonOf, type Offer } from './data';
import { keeper } from './keep';
import { observeMemory, restoreMemory } from './memory';
import {
  dtypeName,
  entityKind,
  firstArrayDataset,
  observeView,
  shapeOf,
  type ViewState,
} from './modes';
import { observeSelection } from './selection';
import { keepSettings } from './settings';
import { observeSlicers } from './slicer';
import { applyContext } from './theme';
import { observeTicks } from './ticks';
import type { Mode, ViewMemory } from './view';
import { wordsFor, type Words } from './words';

/** The object that is open, for CLIO's frame and the agent. */
interface Shown {
  locator: string;
  kind: 'dataset' | 'group' | 'other';
  /** A dataset's dimensions; empty for a scalar. */
  shape?: number[];
  dtype?: string;
}

/** What the page kept: `requested` is the place CLIO asked for when it did. */
interface Kept {
  requested?: string;
  view: ViewMemory;
}

/** Most values Copy gives as a table; of a larger dataset it gives the reference. */
const MAX_COPIED = 250_000;
/** What a format is called, and what a file of it is. */
const FORMATS: Record<string, { label: string; mimeType: string }> = {
  csv: { label: 'CSV', mimeType: 'text/csv' },
  json: { label: 'JSON', mimeType: 'application/json' },
  npy: { label: 'NPY', mimeType: 'application/octet-stream' },
  tiff: { label: 'TIFF', mimeType: 'image/tiff' },
  png: { label: 'PNG', mimeType: 'image/png' },
};
const PICTURE = 'png';
const ICONS: Record<Mode, string> = {
  table: 'table',
  plot: 'chart-line',
  image: 'image',
  attributes: 'tags',
};

/** Classic NetCDF's magic: "CDF" then version 1, 2 (64-bit offsets) or 5 (CDF-5). */
function isClassicNetcdf(bytes: Uint8Array): boolean {
  return (
    bytes[0] === 0x43 && bytes[1] === 0x44 && bytes[2] === 0x46 && [1, 2, 5].includes(bytes[3] ?? 0)
  );
}

function keptOf({ context }: View): Kept | undefined {
  const kept = context.memory as unknown as Kept | undefined;
  return kept && kept.requested === context.locator ? kept : undefined;
}

/** The values of a small dataset as rows of tab-separated text; of any other its reference. */
async function contentsOf(view: View, shown: Shown | undefined): Promise<string> {
  const file = view.file?.name ?? '';
  if (!shown) return file;
  const { kind, shape, dtype, locator } = shown;
  const reference = `${file}::${locator}`;
  if (kind !== 'dataset' || !shape || shape.length > 2) return reference;
  if (dtype === 'compound' || dtype === 'string') return reference;
  if (shape.reduce((count, size) => count * size, 1) > MAX_COPIED) return reference;
  const bytes = await readValues(view, { path: locator, form: 'json' });
  const values = JSON.parse(new TextDecoder().decode(bytes)) as unknown;
  if (!Array.isArray(values)) return String(values);
  const wide = shape[1] ?? 1;
  const rows = Array.from({ length: shape[0] ?? 0 }, (_, row) =>
    values.slice(row * wide, (row + 1) * wide).map(String),
  );
  return rows.map((row) => row.join('\t')).join('\n');
}

const namesOf = (offers: Offer[]) =>
  JSON.stringify(offers.map(({ format, path, selection }) => [format, path, selection]));

async function pictureShown(): Promise<ArrayBuffer> {
  const canvas = document.querySelector('canvas');
  const blob = await new Promise<Blob | null>((resolve) => {
    if (canvas) canvas.toBlob(resolve, 'image/png');
    else resolve(null);
  });
  if (!blob) throw new Error('There is no picture to save.');
  return blob.arrayBuffer();
}

function Viewer({
  view,
  words,
  handlers,
  rootGroup,
}: {
  view: View;
  words: Words;
  handlers: Handlers;
  rootGroup: unknown;
}) {
  const kept = useRef(keptOf(view));
  // The object to open. CLIO may ask for another later, with a new `nonce`.
  const [start, setStart] = useState({
    nonce: 0,
    locator: kept.current?.view.locator ?? view.context.locator,
  });
  const requested = useRef(view.context.locator);
  const [locator, setLocator] = useState(start.locator ?? '/');
  const [revision, setRevision] = useState(0);
  const [shown, setShown] = useState<Shown>();
  const [state, setState] = useState<ViewState>();
  // What h5web would save. It says so at every drawing, and only another set draws CLIO's menu.
  const offersNow = useRef<Offer[]>([]);
  const [offers, setOffers] = useState<Offer[]>([]);
  const offered = useCallback((next: Offer[]) => {
    const same = namesOf(next) === namesOf(offersNow.current);
    offersNow.current = next;
    if (!same) setOffers(next);
  }, []);
  const [refused, setRefused] = useState<string>();
  const root = useRef<HTMLDivElement>(null);
  const locatorNow = useRef(locator);
  locatorNow.current = locator;
  const frame = useRef<ReturnType<typeof observeView>>(undefined);
  const memory = useRef<ReturnType<typeof observeMemory>>(undefined);
  // The object the reader picked in the tree last; the one that opens first is no pick.
  const picked = useRef<string | null>(undefined);

  const fetcher = useMemo(() => fetcherOf(view, rootGroup), [rootGroup, view]);
  const getExportURL = useMemo(() => exportsOf(view, offered), [offered, view]);

  useEffect(() => {
    if (!root.current) return undefined;
    return observeSelection(root.current, (selected) => {
      picked.current = picked.current === undefined ? null : selected;
      setLocator(selected);
      setRefused(undefined);
    });
  }, []);

  useEffect(() => {
    const element = root.current;
    if (!element) return undefined;
    const before = kept.current?.view;
    const observed = observeView(element, setState, before);
    frame.current = observed;
    const stopSlicers = observeSlicers(element);
    const stopTicks = observeTicks(element);
    const keep = keeper(view);
    const remembering = observeMemory(
      element,
      () => locatorNow.current,
      (now) => {
        const value: Kept = { requested: requested.current, view: now };
        keep(value as unknown as Json);
      },
    );
    memory.current = remembering;
    let stopRestoring: (() => void) | undefined;
    if (before) {
      remembering.pause(true);
      const done = () => {
        kept.current = undefined;
        remembering.pause(false);
      };
      stopRestoring = restoreMemory(element, before, (mode) => observed.show({ mode }), done);
    }
    return () => {
      stopRestoring?.();
      frame.current = undefined;
      memory.current = undefined;
      remembering.dispose();
      stopSlicers();
      stopTicks();
      observed.dispose();
    };
  }, [view]);

  useEffect(() => memory.current?.report(), [locator]);

  const onEntity = useCallback(
    (entity: ProvidedEntity) => {
      const kind = entityKind(entity);
      const dtype = 'type' in entity && entity.type ? dtypeName(entity.type) : undefined;
      setShown({ locator, kind, shape: shapeOf(entity), dtype });
      if (picked.current === locator && kind === 'dataset') frame.current?.opened();
      if (entity.kind !== EntityKind.Unresolved) return;
      // A link into a file outside the workspace: opening it asks the person, once.
      view.data('link', { path: locator }).then(
        ({ value }) => {
          if ((value as { followed: boolean }).followed) setRevision((count) => count + 1);
        },
        (error: unknown) => {
          if (locatorNow.current === locator) setRefused(reasonOf(error));
        },
      );
    },
    [locator, view],
  );

  // What CLIO's frame shows, and what the agent reads.
  const display = state?.modes.some((mode) => mode !== 'attributes') ?? false;
  const inspecting = state?.mode === 'attributes';
  const saved = useMemo(() => {
    const ofObject = offers[0]?.path === locator || (shown?.kind === 'group' && display);
    return display && !inspecting && ofObject ? offers : [];
  }, [display, inspecting, locator, offers, shown?.kind]);
  const pictured = state?.mode === 'plot' || state?.mode === 'image';
  const facts = useMemo(
    () =>
      [
        shown && shown.locator !== '/' ? shown.locator : '',
        shown?.shape ? shown.shape.join(' × ') || words.scalar : '',
        shown?.dtype ?? '',
      ].filter(Boolean),
    [shown, words],
  );
  useEffect(() => {
    if (!state) return;
    const { modes, mode, explorer } = state;
    void view.controls({
      facts: facts.map((text) => ({ text })),
      modes: modes.length
        ? [
            {
              id: 'mode',
              label: words.showAs,
              value: mode ?? 'none',
              options: modes.map((id) => ({ id, label: words[id], icon: ICONS[id] })),
            },
          ]
        : [],
      buttons: [
        { id: 'explorer', label: words.explorer, icon: 'panel-left', pressed: explorer },
      ],
      exports: [
        ...saved.map(({ format, selection }) => ({
          id: format,
          label: FORMATS[format]?.label ?? format,
          description: selection ? words.slice : words.whole,
        })),
        ...(pictured
          ? [{ id: PICTURE, label: FORMATS[PICTURE]!.label, description: words.picture }]
          : []),
      ],
      contents: true,
    });
    const at = saved[0]?.selection;
    void view.state([
      `${view.file?.name}: ${facts.join(', ') || 'the whole file'}`,
      mode ? `Shown as ${mode}${at ? `, at the slice [${at}]` : ''}` : 'There is nothing to show of it',
      explorer ? 'The tree of the file is open' : 'The tree of the file is closed',
    ]);
  }, [facts, pictured, saved, state, view, words]);

  useEffect(() => {
    const text = facts.join(', ');
    const object = shown && shown.locator !== '/' ? shown.locator : undefined;
    void view.selection(object ? { label: text, locator: object, text } : null);
  }, [facts, shown, view]);

  // h5web offers modes once its main area is drawn.
  const drawn = Boolean(state?.modes.length) || shown !== undefined;
  useEffect(() => {
    if (drawn) view.ready();
  }, [drawn, view]);

  const now = useRef({ state, shown });
  now.current = { state, shown };
  useEffect(() => {
    Object.assign(handlers, {
      control: ({ id, value }) => {
        const { state: at } = now.current;
        if (id === 'explorer') frame.current?.show({ explorer: !at?.explorer });
        else if (value !== at?.mode) frame.current?.show({ mode: value as Mode });
        // Attributes again returns to the display.
        else if (value === 'attributes')
          frame.current?.show({ mode: at?.modes.find((mode) => mode !== 'attributes') });
      },
      focus: (place) => {
        if (!place.startsWith('/')) return false;
        kept.current = undefined;
        requested.current = place;
        setLocator(place);
        setRefused(undefined);
        setStart(({ nonce }) => ({ nonce: nonce + 1, locator: place }));
        return true;
      },
      export: async (id) => {
        const offer = offersNow.current.find(({ format }) => format === id);
        if (!offer && id !== PICTURE) throw new Error(`${id} is not offered for this.`);
        const bytes = offer ? await offer.bytes() : await pictureShown();
        const name = (offer?.path ?? locatorNow.current).split('/').at(-1) || 'data';
        return { name: `${name}.${id}`, mimeType: FORMATS[id]!.mimeType, bytes };
      },
      contents: () => contentsOf(view, now.current.shown),
      fileChanged: () => setRevision((count) => count + 1),
    } satisfies Handlers);
  }, [handlers, view]);

  return (
    <div className="viewer-root" ref={root}>
      {refused ? (
        <p className="viewer-says" role="status">
          {refused}
        </p>
      ) : null}
      <H5GroveProvider
        url=""
        filepath={view.file?.name ?? ''}
        fetcher={fetcher}
        getExportURL={getExportURL}
        resetKeys={[revision]}
      >
        <ReportBoundary key={`${locator} ${revision}`}>
          <Suspense fallback={null}>
            <EntityReport locator={locator} onEntity={onEntity} />
          </Suspense>
        </ReportBoundary>
        <Suspense fallback={null}>
          <StartPath requested={start.locator}>
            {(path) => <App key={start.nonce} initialPath={path} sidebarOpen disableDarkMode />}
          </StartPath>
        </Suspense>
      </H5GroveProvider>
    </div>
  );
}

/**
 * The object to open: the one asked for, or else the file's first array
 * dataset, so a file opens on its data rather than on a root group h5web has
 * nothing to show for. A root with a NeXus `default` keeps h5web's own pick.
 */
function StartPath({
  requested,
  children,
}: {
  requested?: string;
  children: (path: string) => ReactNode;
}) {
  const { entitiesStore } = useDataContext();
  return children(requested ?? firstArrayDataset((path) => entitiesStore.get(path)));
}

/**
 * Tells the page the shape and type of the open object. h5web has already read
 * this entity to show it, so this is answered from its cache.
 */
function EntityReport({
  locator,
  onEntity,
}: {
  locator: string;
  onEntity: (entity: ProvidedEntity) => void;
}) {
  const entity = useEntity(locator);
  const report = useRef(onEntity);
  useEffect(() => {
    report.current = onEntity;
  });
  useEffect(() => report.current(entity), [entity]);
  return null;
}

/** A failed read is h5web's to show; the report just stays quiet. */
class ReportBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  override state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  override render() {
    return this.state.failed ? null : this.props.children;
  }
}

/** Shown before h5web: what is being waited for, or why the file cannot be read. */
function say(
  element: HTMLElement,
  text: string,
  { detail, again }: { detail?: string; again?: { label: string; run: () => void } },
) {
  const line = Object.assign(document.createElement('p'), {
    className: 'viewer-says',
    textContent: text,
  });
  line.setAttribute('role', 'status');
  if (detail) line.append(Object.assign(document.createElement('span'), { textContent: detail }));
  if (again) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = again.label;
    button.onclick = again.run;
    line.append(button);
  }
  element.replaceChildren(line);
}

async function open(element: HTMLElement): Promise<void> {
  const handlers: Handlers = {
    context: ({ theme }) => applyContext(document, theme),
  };
  // The kit calls what is in `handlers` at the time, which the viewer fills in.
  const view = await connect({
    control: (used) => handlers.control?.(used),
    focus: (locator) => handlers.focus?.(locator) ?? false,
    export: (id) => handlers.export!(id),
    contents: () => handlers.contents!(),
    fileChanged: () => handlers.fileChanged?.(),
    context: (context) => handlers.context?.(context),
  });
  const words = wordsFor(view.context.locale);
  applyContext(document, view.context.theme);

  const magic = view.read(0, 4).catch(() => undefined); // the reader says what is wrong
  const begin = async () => {
    let rootGroup: unknown;
    // CLIO says how far it is while it installs what reads HDF5, for the first file of a computer.
    const preparing = ({ message: detail }: { message?: string }) => {
      say(element, words.preparing, { detail });
      view.ready();
    };
    try {
      const [row] = await readObjects(view, 'objects', ['/'], preparing);
      if (!row || 'error' in row) throw new Error(row?.error);
      rootGroup = row.value;
    } catch (error) {
      const start = await magic;
      if (start && isClassicNetcdf(new Uint8Array(start.bytes))) {
        await view.unsupported(words.classic);
        return;
      }
      say(element, `${words.failed}: ${reasonOf(error)}`, {
        again: {
          label: words.retry,
          run: () => {
            element.replaceChildren();
            void begin();
          },
        },
      });
      view.ready();
      return;
    }
    element.replaceChildren();
    keepSettings(view);
    createRoot(element).render(
      <StrictMode>
        <Viewer handlers={handlers} rootGroup={rootGroup} view={view} words={words} />
      </StrictMode>,
    );
  };
  await begin();
}

const element = document.getElementById('root');
if (element) void open(element);
