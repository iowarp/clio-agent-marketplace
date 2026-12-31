import { FlaskConicalIcon } from 'lucide-react';
import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import type { View } from './@clio/view-kit.js';
import { StateView, ViewKitProvider } from './@clio/view-kit-react.js';
import { LogView, type KeptLog } from './log-view';
import { asked, isSavedCopy, readCalls } from './page';
import type { ScienceLog } from './types';
import { say } from './words';

/** The entry an address names: `<study>/<entry>`, or the entry alone. */
const entryOf = (locator: string) => locator.split('/').at(-1)!;

function Study({ view, first }: { view: View; first?: string }) {
  const [log, setLog] = useState<ScienceLog>();
  const [failed, setFailed] = useState('');
  const [focus, setFocus] = useState(first ? { id: entryOf(first), at: 1 } : undefined);
  const [again, setAgain] = useState(0);
  useEffect(() => {
    asked.focus = (locator) => {
      setFocus((before) => ({ id: entryOf(locator), at: (before?.at ?? 0) + 1 }));
      return true;
    };
  }, []);
  useEffect(
    () =>
      view.follow(
        'study',
        {},
        ({ value }) => {
          setFailed('');
          setLog(value as unknown as ScienceLog);
        },
        (error) => setFailed(error.message),
      ),
    [again, view],
  );
  useEffect(() => {
    // The export keeps what was read until the page is ready.
    if (log && isSavedCopy(view))
      void readCalls(view)
        .catch(() => undefined)
        .then(() => view.ready());
    else if (log || failed) view.ready();
  }, [failed, log, view]);

  if (!log)
    return failed ? (
      <StateView
        action={{ label: say('Retry'), onClick: () => setAgain((times) => times + 1) }}
        detail={failed}
        kind="error"
        size="viewer"
        title={say('The science log could not be read')}
      />
    ) : (
      <StateView kind="loading" size="viewer" title={say('Loading the study')} />
    );
  if (!log.in_study)
    return (
      <div className="grid h-full place-content-center justify-items-center gap-2 p-6 text-center">
        <FlaskConicalIcon aria-hidden="true" className="size-6 text-muted-foreground" />
        <h2 className="text-h3 font-semibold">{say('No study yet')}</h2>
        <p className="max-w-sm text-ui text-muted-foreground">
          {say(
            'When CLIO measures or runs something to answer a question, it records the question, what it tried and what it found here.',
          )}
        </p>
      </div>
    );
  const kept = (view.context.memory ?? {}) as unknown as Record<string, Partial<KeptLog>>;
  return (
    <LogView
      focus={focus}
      kept={kept[log.study]}
      key={log.study}
      onWriteReport={async () => {
        const result = await view.callTool('write_report', { wait: false });
        const said = result.structuredContent as { accepted?: boolean; error?: string } | undefined;
        if (result.isError || said?.accepted === false)
          throw new Error(said?.error || say('The report could not be started.'));
      }}
      study={log}
      view={view}
    />
  );
}

export function draw(element: HTMLElement, view: View, first?: string): void {
  createRoot(element).render(
    <ViewKitProvider>
      <Study first={first} view={view} />
    </ViewKitProvider>,
  );
}
