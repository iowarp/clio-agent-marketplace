import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { Json, View } from './@clio/view-kit.js';
import { parseMeshArtifact, type MeshFormat, type ParsedFeaMesh } from './@clio/view-kit-mesh.js';
import { readStep } from './step';
import { say } from './words';

/** One named number of the script that made the part (`dimensions.py`). */
export interface Dimension {
  name: string;
  value: number;
  whole: boolean;
  unit: string;
  low: number | null;
  high: number | null;
  label: string;
}

/** What the plugin's data functions say of a script that gives no part. */
interface Failed {
  failed: { message: string };
}

interface Listed {
  script: string;
  /** The part keeps its own numbers, and the script stays as it is. */
  variant: boolean;
  /** The script is another than the one the part was made with. */
  stale: boolean;
  dimensions: Dimension[];
}

interface Built {
  id: string;
  files: { name: string; size: number; open: boolean }[];
  seconds: number;
}

export type Values = Readonly<Record<string, number>>;

export type Work =
  | { step: 'none' }
  /** The numbers are read. */
  | { step: 'reading' }
  | { step: 'building' }
  | { step: 'built'; seconds: number }
  | { step: 'saving' }
  | { step: 'failed'; why: string; doing: 'reading' | 'building' | 'saving' };

/** The script beside a part, by the rules of `plugin.py`: its list of parts, or its own name. */
function hasScript(view: View): boolean {
  const stem = view.file!.name.replace(/\.[^.]+$/u, '');
  return view.companions.some(({ name }) => name === `${stem}.parts.json` || name === `${stem}.py`);
}

const whyOf = (error: unknown) => (error instanceof Error ? error.message : String(error));

/** `NAME`, `wallHeight` or `wall_height` as a person reads it. */
export function nameOf({ name }: Dimension): string {
  const words = name
    .replace(/([a-z\d])([A-Z])/gu, '$1 $2')
    .replace(/_+/gu, ' ')
    .trim()
    .toLowerCase();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export function valueText({ unit }: Dimension, value: number): string {
  return `${value}${unit && unit !== '°' ? ' ' : ''}${unit}`;
}

/**
 * The dimensions of a part a script made, and the part with other ones. A changed number runs the
 * script again in the plugin's own folder: the file stays as it is until the person saves.
 */
export function useDimensions(view: View, format: MeshFormat, kept?: { open: boolean; values: Values }) {
  const [open, setOpen] = useState(kept?.open ?? false);
  const [listed, setListed] = useState<Listed>();
  const [values, setValues] = useState<Values>(kept?.values ?? {});
  const [mesh, setMesh] = useState<ParsedFeaMesh>();
  const [work, setWork] = useState<Work>({ step: 'none' });
  /** What CLIO gets ready before the first use, in its words. */
  const [told, setTold] = useState('');
  const [there, setThere] = useState(() => hasScript(view));
  const built = useRef<Built | undefined>(undefined);
  /** The files as they were when the script was read: what is saved is an edit of those. */
  const versions = useRef(new Map<string, string>());
  const running = useRef<AbortController | undefined>(undefined);

  /** One question to the plugin, in place of the one before it. */
  const ask = useCallback(
    async <T,>(name: string, args: { [key: string]: Json }, signal: AbortSignal): Promise<T> => {
      const { value } = await view.data<T | Failed>(name, args, {
        signal,
        progress: ({ message }) => !signal.aborted && setTold(message ?? ''),
      });
      if (value && typeof value === 'object' && 'failed' in value)
        throw new Error(value.failed.message);
      return value as T;
    },
    [view],
  );
  const begin = useCallback(() => {
    running.current?.abort();
    const controller = new AbortController();
    running.current = controller;
    setTold('');
    return controller.signal;
  }, []);
  useEffect(() => () => running.current?.abort(), []);

  const build = useCallback(
    async (wanted: Values) => {
      const signal = begin();
      if (!Object.keys(wanted).length) {
        built.current = undefined;
        setMesh(undefined);
        return setWork({ step: 'none' });
      }
      setWork({ step: 'building' });
      try {
        const made = await ask<Built>('build', { values: { ...wanted } }, signal);
        const file = made.files.find((row) => row.open)!;
        const { bytes } = await view.data('built', { id: made.id, name: file.name }, { signal });
        const parsed = await parseMeshArtifact(new Uint8Array(bytes!), format, { readStep });
        if (signal.aborted) return;
        built.current = made;
        setMesh(parsed);
        setWork({ step: 'built', seconds: made.seconds });
      } catch (error) {
        if (signal.aborted) return;
        built.current = undefined;
        setMesh(undefined);
        setWork({ step: 'failed', why: whyOf(error), doing: 'building' });
      }
    },
    [ask, begin, format, view],
  );

  const read = useCallback(
    async (wanted: Values) => {
      const signal = begin();
      setWork({ step: 'reading' });
      const now = [view.file!, ...view.companions].map(
        ({ name, version }) => [name, version] as const,
      );
      try {
        const next = await ask<Listed>('dimensions', {}, signal);
        if (signal.aborted) return;
        versions.current = new Map(now);
        setListed(next);
        // A number the script has not any more, or has like this now, is no change.
        const same = Object.fromEntries(
          Object.entries(wanted).filter(([name, value]) =>
            next.dimensions.some((row) => row.name === name && row.value !== value),
          ),
        );
        setValues(same);
        await build(same);
      } catch (error) {
        if (!signal.aborted) setWork({ step: 'failed', why: whyOf(error), doing: 'reading' });
      }
    },
    [ask, begin, build, view],
  );

  const latest = useRef({ open, values, saving: false });
  useEffect(() => {
    latest.current = { open, values, saving: work.step === 'saving' };
  });
  useEffect(() => {
    if (open && there) void read(latest.current.values);
  }, [open, read, there]);

  /** The file or something beside it is another now. */
  const fileChanged = useCallback(() => {
    const now = hasScript(view);
    setThere(now);
    if (now && latest.current.open && !latest.current.saving) void read(latest.current.values);
  }, [read, view]);

  const change = useCallback(
    (name: string, value: number) => {
      const from = listed?.dimensions.find((row) => row.name === name)?.value;
      const { [name]: _, ...others } = values;
      const next = value === from ? others : { ...others, [name]: value };
      setValues(next);
      void build(next);
    },
    [build, listed, values],
  );
  const undo = useCallback(() => {
    setValues({});
    void build({});
  }, [build]);

  const changes = useMemo(
    () => listed?.dimensions.filter((row) => values[row.name] !== undefined) ?? [],
    [listed, values],
  );

  /** Offer the new files to the person's Save; `saved` has the part as it is then, and its version. */
  const save = useCallback(
    async (saved: (mesh: ParsedFeaMesh, version: string) => void) => {
      const made = built.current;
      if (!made || !mesh || !listed) return;
      const signal = begin();
      setWork({ step: 'saving' });
      try {
        const files = [];
        for (const { name, open: isOpen } of made.files) {
          const { bytes } = await view.data('built', { id: made.id, name }, { signal });
          files.push({
            target: isOpen ? ({ kind: 'open' } as const) : ({ kind: 'companion', name } as const),
            bytes: bytes!,
            version: versions.current.get(name),
          });
        }
        const summary = changes
          .map((row) => {
            const [from, to] = [valueText(row, row.value), valueText(row, values[row.name]!)];
            return `${nameOf(row)} (${row.name}) from ${from} to ${to}`;
          })
          .join(', ');
        const { state, files: now, message } = await view.propose(files, summary, { signal });
        if (state === 'saved') {
          built.current = undefined;
          setValues({});
          setMesh(undefined);
          setWork({ step: 'none' });
          saved(mesh, now[made.files.findIndex((row) => row.open)]!.version);
          latest.current = { ...latest.current, values: {}, saving: false };
          void read({});
        } else if (state === 'failed') setWork({ step: 'failed', why: message, doing: 'saving' });
        else setWork({ step: 'built', seconds: made.seconds });
      } catch (error) {
        if (!signal.aborted) setWork({ step: 'failed', why: whyOf(error), doing: 'saving' });
      }
    },
    [begin, changes, listed, mesh, read, values, view],
  );

  return {
    /** A script made this part, and it is beside it. */
    available: there,
    open,
    setOpen,
    listed,
    values,
    changes,
    mesh,
    work,
    told,
    change,
    undo,
    save,
    retry: () => void (work.step === 'failed' && work.doing === 'reading' ? read(values) : build(values)),
    fileChanged,
    maySave: view.offers('clio/file/propose'),
  };
}

export type Dimensions = ReturnType<typeof useDimensions>;

/** For the agent: the script's numbers, and what the person changed and did not save. */
export function dimensionLines({ changes, listed, open, values }: Dimensions): string[] {
  if (!open || !listed?.dimensions.length) return [];
  const all = listed.dimensions.map((row) => `${row.name} ${valueText(row, row.value)}`).join(', ');
  const lines = [`Dimensions of ${listed.script}: ${all}`];
  if (changes.length)
    lines.push(
      'Changed by the person and not saved: ' +
        changes.map((row) => `${row.name} to ${valueText(row, values[row.name]!)}`).join(', '),
    );
  return lines;
}

/** What is said while the plugin's packages come, before CLIO says how far it is. */
export const gettingReady = () =>
  say(
    'Getting CadQuery ready. The first use on this computer downloads it, several hundred MB, which can take some minutes.',
  );
