import type { View } from './@clio/view-kit.js';
import { useCall } from './page';
import { parseCallReference, type ScienceEntry } from './types';
import { MessageSquareTextIcon } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { lineage, sourceFiles, type LineageRow, type SourceFile } from './log-model';
import { humanizeToolName, summarizeCallAction } from './log-explorer';
import { Button } from './@clio/view-kit-react.js';
import { formatLocale } from './local';
import { say } from './words';

/** How the log panel reaches the calls and files a study cites. */
export interface ScienceCallLinks {
  nameOf?: (entryId: string) => string;
  /** Scroll the transcript to one recorded call, in the session that made it. */
  onViewCall?: (sessionId: string, callId: string) => void;
  /** The page, which opens files and reads what a call ran. */
  page: View;
  /** Branch titles by session id, to name the session that made a call. */
  titles: ReadonlyMap<string, string>;
}

function formatTime(timestamp: string): string {
  const time = new Date(timestamp);
  if (!timestamp || Number.isNaN(time.getTime())) return timestamp;
  return new Intl.DateTimeFormat(formatLocale(), {
    dateStyle: 'medium',
    timeStyle: 'medium',
  }).format(time);
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <p className="min-w-0 [overflow-wrap:anywhere]">
      <span className="text-muted-foreground">{label}: </span>
      {children}
    </p>
  );
}

function ViewCall({
  session,
  callId,
  links,
}: {
  session: string;
  callId: string;
  links: ScienceCallLinks;
}) {
  if (!links.onViewCall || !session || !callId) return null;
  return (
    <Button
      aria-label={say('View call {callId} in transcript', { callId })}
      className="h-5 px-1.5 text-caption"
      onClick={() => links.onViewCall!(session, callId)}
      size="xs"
      type="button"
      variant="ghost"
    >
      <MessageSquareTextIcon aria-hidden="true" /> {say('View in transcript')}
    </Button>
  );
}

/** A cited file: its path (linked when the surface carries it) and its hash. */
function FileLine({
  label,
  file,
  links,
}: {
  label: string;
  file: { artifactId: string; path: string; sha256: string };
  links: ScienceCallLinks;
}) {
  const name = file.path || file.artifactId || say('unnamed file');
  // A file is an artifact, whose version is the one that was used.
  const opens = Boolean(file.artifactId);
  return (
    <li className="min-w-0 [overflow-wrap:anywhere]">
      <span className="text-muted-foreground">{label}: </span>
      {opens ? (
        <button
          className="cursor-pointer text-left font-mono underline underline-offset-2"
          onClick={() => void links.page.open({ kind: 'artifact', id: file.artifactId })}
          type="button"
        >
          {name}
        </button>
      ) : (
        <span className="font-mono">{name}</span>
      )}
      {file.sha256 ? (
        <span className="ml-1.5 font-mono text-muted-foreground" data-hint="SHA-256">
          sha256 {file.sha256}
        </span>
      ) : null}
    </li>
  );
}

const DIRECTION_LABEL: Record<SourceFile['direction'], string> = {
  used: say('Read', {}, 'past tense'),
  generated: say('Wrote'),
  script: say('Script'),
};

/**
 * What a cited call ran and where: its environment, the script's hash and, with `files`, what it
 * read and wrote. Read when shown.
 */
function CallFacts({
  callId,
  session,
  files,
  links,
}: {
  callId: string;
  session: string;
  files: boolean;
  links: ScienceCallLinks;
}) {
  const record = useCall(links.page, session, callId);
  if (!record) return <p role="status">{say("Reading the call's record…")}</p>;
  if (record instanceof Error)
    return (
      <p className="text-muted-foreground">
        {say("The call's record is not available: {message}", { message: record.message })}
      </p>
    );
  const { environment } = record;
  const versions = [
    environment.clio_version && `CLIO ${environment.clio_version}`,
    environment.python_version && `Python ${environment.python_version}`,
    environment.image_digest && say('image {digest}', { digest: environment.image_digest }),
  ].filter(Boolean);
  const script = record.files.find((file) => file.direction === 'script');
  const others = record.files.filter((file) => file !== script);
  return (
    <div className="grid min-w-0 gap-0.5" data-slot="science-call-record">
      <Fact label={say('Environment')}>
        {environment.tier || say('not recorded')}
        {versions.length ? (
          <span className="text-muted-foreground"> ({versions.join(', ')})</span>
        ) : null}
      </Fact>
      <Fact label={say('Script')}>
        {script ? (
          <span className="font-mono">sha256 {script.sha256}</span>
        ) : (
          say('no script recorded')
        )}
        {script?.command ? (
          <span className="font-mono">{say(', run as {command}', { command: script.command })}</span>
        ) : null}
      </Fact>
      {files ? (
        <ul className="grid min-w-0 gap-0.5">
          {others.map((file, index) => (
            <FileLine
              file={{ artifactId: file.artifact_id, path: file.path, sha256: file.sha256 }}
              key={index}
              label={file.direction === 'used' ? say('Input') : say('Output')}
              links={links}
            />
          ))}
          {others.length ? null : (
            <li className="text-muted-foreground">{say('No files were recorded for this call.')}</li>
          )}
        </ul>
      ) : null}
    </div>
  );
}

/** One cited call of an observation: plain action summary, with raw tool/args in Technical details. */
function SourceRow({
  row,
  files,
  open,
  links,
}: {
  row: LineageRow;
  files: readonly SourceFile[];
  open: boolean;
  links: ScienceCallLinks;
}) {
  const { label, detail } = summarizeCallAction(row);
  const args = Object.keys(row.args).length ? JSON.stringify(row.args) : '';
  return (
    <li className="grid min-w-0 gap-1 border-l pl-2.5" data-slot="science-source">
      <p className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-0.5">
        <span className="font-medium text-foreground">{label}</span>
        {detail ? <span className="text-muted-foreground">{detail}</span> : null}
        <ViewCall callId={row.callId} links={links} session={row.session} />
      </p>
      {row.startedAt || row.completedAt ? (
        <Fact label={say('Ran')}>
          {row.startedAt ? <time dateTime={row.startedAt}>{formatTime(row.startedAt)}</time> : null}
          {row.startedAt && row.completedAt ? ' – ' : null}
          {row.completedAt ? (
            <time dateTime={row.completedAt}>{formatTime(row.completedAt)}</time>
          ) : null}
        </Fact>
      ) : null}
      {row.session ? (
        <Fact label={say('Branch')}>{links.titles.get(row.session) || row.session}</Fact>
      ) : null}
      {files.length ? (
        <ul className="grid min-w-0 gap-0.5">
          {files.map((file, index) => (
            <FileLine
              file={file}
              key={`${file.direction}:${index}`}
              label={DIRECTION_LABEL[file.direction]}
              links={links}
            />
          ))}
        </ul>
      ) : null}
      <details className="min-w-0 text-caption">
        <summary className="cursor-pointer text-muted-foreground hover:text-foreground">
          {say('Technical details')}
        </summary>
        <div className="mt-1 grid min-w-0 gap-0.5 border-l pl-2">
          {row.tool ? (
            <Fact label={say('Tool')}>
              <span className="font-mono">{row.tool}</span>
            </Fact>
          ) : null}
          {row.callId ? (
            <Fact label={say('Call ID')}>
              <span className="font-mono">{row.callId}</span>
            </Fact>
          ) : null}
          {args ? (
            <Fact label={say('Arguments')}>
              <code className="font-mono">{args}</code>
            </Fact>
          ) : null}
          {row.digest ? (
            <Fact label={say('Result digest')}>
              <span className="font-mono" data-hint={say('Result digest (SHA-256)')}>
                sha256 {row.digest}
              </span>
            </Fact>
          ) : null}
          {open && row.callId ? <CallFacts callId={row.callId} files={false} links={links} session={row.session} /> : null}
        </div>
      </details>
    </li>
  );
}

/**
 * An observation's sources: plain-language summary of what produced it, with
 * expandable details and Technical details for raw tool names, arguments, and hashes.
 */
export function ObservationSources({
  entry,
  links,
}: {
  entry: ScienceEntry;
  links: ScienceCallLinks;
}) {
  const [open, setOpen] = useState(false);
  const rows = lineage(entry);
  if (!rows.length) return null;
  const files = sourceFiles(entry);
  const uniqueActions = [...new Set(rows.map((row) => humanizeToolName(row.tool)))];
  return (
    <details
      className="min-w-0 text-caption"
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary className="cursor-pointer text-muted-foreground hover:text-foreground">
        {say('Produced by: {actions} ({count})', { actions: uniqueActions.join(', '), count: rows.length })}
      </summary>
      <ul className="mt-1.5 grid min-w-0 gap-2">
        {rows.map((row, index) => (
          <SourceRow
            files={files.filter((file) => !file.callId || file.callId === row.callId)}
            key={`${row.callId}:${index}`}
            links={links}
            open={open}
            row={row}
          />
        ))}
      </ul>
    </details>
  );
}

/**
 * The analysis call behind a claim or an Evidence entry: what it ran, its input
 * files with their hashes and its environment, followable to its turn in the
 * transcript. Collapsed by default; the record is read when opened.
 */
export function AnalysisCall({
  reference,
  session,
  links,
}: {
  reference: string;
  /** The session of the entry, for a reference that names no session. */
  session: string;
  links: ScienceCallLinks;
}) {
  const [open, setOpen] = useState(false);
  const call = parseCallReference(reference);
  if (!call.callId) return null;
  return (
    <details
      className="min-w-0 text-caption"
      data-slot="science-analysis"
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary className="cursor-pointer text-muted-foreground hover:text-foreground">
        {say('Analysis: {call}', { call: call.callId })}
      </summary>
      <div className="mt-1 grid min-w-0 gap-0.5 border-l pl-2">
        <p>
          <ViewCall callId={call.callId} links={links} session={call.session || session} />
        </p>
        {open ? <CallFacts callId={call.callId} files links={links} session={call.session || session} /> : null}
      </div>
    </details>
  );
}
