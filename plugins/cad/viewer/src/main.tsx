import './model.css';

import { EyeIcon } from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import type { Json, View } from './@clio/view-kit.js';
import {
  parseMeshArtifact,
  supportsWebGL,
  type MeshFormat,
  type ParsedFeaMesh,
} from './@clio/view-kit-mesh.js';
import { StateView, ViewKitProvider } from './@clio/view-kit-react.js';
import { useDimensions, type Values } from './dimensions';
import { formatBytes, formatOf } from './format';
import { ModelView, type KeptView } from './model-view';
import { asked, connectPage, keeper } from './page';
import { readStep } from './step';
import { say, speak } from './words';

/** A larger file is read when the person says so. */
const ASK_ABOVE_BYTES = 8 * 1024 * 1024;

/** What the page keeps of a file: that it was read although it is large, and how it was left. */
interface Kept {
  dimensions?: { open: boolean; values: Values };
  /** Of which version of the file `view` is. */
  version: string;
  anyway: boolean;
  view?: KeptView;
}

type Reading =
  | { step: 'asking' }
  | { step: 'reading' }
  | { step: 'shown'; mesh: ParsedFeaMesh }
  | { step: 'failed'; why: string };

function Model({ view, format }: { view: View; format: MeshFormat }) {
  const [file, setFile] = useState(view.file!);
  const [kept] = useState(() => view.context.memory as unknown as Kept | undefined);
  const dimensions = useDimensions(view, format, kept?.dimensions);
  const { fileChanged, open, values } = dimensions;
  const [anyway, setAnyway] = useState(kept?.anyway ?? false);
  const [reading, setReading] = useState<Reading>({ step: 'reading' });
  const keep = useMemo(() => keeper(view), [view]);
  const left = useRef<KeptView>(undefined);
  const onKeep = useCallback(
    (now: KeptView) => {
      left.current = now;
      const value: Kept = {
        version: file.version,
        anyway,
        view: now,
        dimensions: { open, values },
      };
      keep(value as unknown as Json);
    },
    [anyway, file.version, keep, open, values],
  );

  const asks = file.size > ASK_ABOVE_BYTES && !anyway;
  /** The version the person saved from here, whose model is on screen already. */
  const held = useRef('');
  const read = useCallback(() => {
    if (asks) return setReading({ step: 'asking' });
    let over = false;
    void (async () => {
      try {
        const bytes = new Uint8Array(await view.readAll());
        const mesh = await parseMeshArtifact(bytes, format, { readStep });
        if (!over) setReading({ step: 'shown', mesh });
      } catch (error) {
        const why = error instanceof Error ? error.message : String(error);
        if (!over) setReading({ step: 'failed', why });
      }
    })();
    return () => {
      over = true;
    };
  }, [asks, format, view]);
  // A new version is read while the one before it stays on screen.
  useEffect(() => (held.current === file.version ? undefined : read()), [read, file.version]);
  useEffect(() => {
    asked.fileChanged = () => {
      setFile(view.file!);
      fileChanged();
    };
  }, [fileChanged, view]);

  const { step } = reading;
  useEffect(() => {
    if (step === 'shown' || step === 'reading') return;
    void view.controls({ facts: step === 'asking' ? [{ text: formatBytes(file.size) }] : [] });
    view.ready();
  }, [file.size, step, view]);

  if (reading.step === 'shown')
    return (
      <ModelView
        dimensions={dimensions}
        format={format}
        kept={kept?.version === file.version ? kept.view : undefined}
        mesh={reading.mesh}
        name={file.name}
        onKeep={onKeep}
        onSaved={(mesh, version) => {
          held.current = version;
          setReading({ step: 'shown', mesh });
          setFile((now) => ({ ...now, version }));
          // A version of a result is shown by a page of its own, which starts from this at once.
          const next: Kept = {
            version,
            anyway,
            view: left.current,
            dimensions: { open, values: {} },
          };
          void view.remember(next as unknown as Json).catch(() => undefined);
        }}
        view={view}
      />
    );
  if (reading.step === 'reading')
    return (
      <StateView kind="loading" size="viewer" title={say('Opening {name}', { name: file.name })} />
    );
  if (reading.step === 'asking')
    return (
      <StateView
        action={{
          label: say('Show it anyway'),
          icon: <EyeIcon aria-hidden="true" />,
          onClick: () => {
            setAnyway(true);
            setReading({ step: 'reading' });
          },
        }}
        detail={say(
          'A model over {limit} is opened only when you ask, to keep the panel quick. The agent can still read all of it.',
          { limit: formatBytes(ASK_ABOVE_BYTES) },
        )}
        kind="too-large"
        size="viewer"
        title={say('{size} is too large to show here', { size: formatBytes(file.size) })}
      />
    );
  return (
    <StateView
      action={{
        label: say('Retry'),
        onClick: () => {
          setReading({ step: 'reading' });
          read();
        },
      }}
      detail={reading.why}
      kind="error"
      size="viewer"
      title={say("Couldn't read it")}
    />
  );
}

/** Says that the browser has no 3D graphics. CLIO's frame still has the download. */
function NoWebGL({ view }: { view: View }) {
  useEffect(() => view.ready(), [view]);
  return (
    <StateView
      detail={say("This browser can't draw 3D graphics, so the model can't be shown here.")}
      kind="no-preview"
      size="viewer"
      title={say('3D view needs WebGL')}
    />
  );
}

async function open(element: HTMLElement): Promise<void> {
  const root = createRoot(element);
  const draw = (locale: string) => {
    speak(locale);
    const format = formatOf(view.file!.name)!;
    root.render(
      // The kit's own words and this page's are read again in another language.
      <ViewKitProvider key={locale}>
        {supportsWebGL() ? <Model format={format} view={view} /> : <NoWebGL view={view} />}
      </ViewKitProvider>,
    );
  };
  const view = await connectPage((locale) => draw(locale));
  draw(view.context.locale);
}

void open(document.getElementById('root')!);
