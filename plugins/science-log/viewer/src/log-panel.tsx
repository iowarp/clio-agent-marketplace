import type { ScienceBranch, ScienceEntry } from './types';
import { ChevronRightIcon, GitBranchIcon, ListIcon, MessageSquareTextIcon } from 'lucide-react';
import { Fragment, useState, type ReactNode } from 'react';
import { EntryKindIcon, ScienceStatus } from './log-icons';
import { linkEntryText } from './entry-text';
import {
  derivedFrom,
  entryHoverHint,
  entryLabel,
  entryReference,
  entryState,
  entrySummary,
  fromCalls,
  lineage,
  measurements,
  outgoing,
  sourceFiles,
  statusReason,
  unknownRunHint,
  type EntryEdge,
} from './log-model';
import { humanizeToolName, summarizeCallAction } from './log-explorer';
import {
  AnalysisCall,
  ObservationSources,
  type ScienceCallLinks,
} from './log-sources';
import { PaneResizeHandle } from './marks';
import { CloseIcon, cn } from './@clio/view-kit-react.js';
import { formatLocale } from './local';
import { say } from './words';

type Row = [label: string, value: ReactNode];

export interface ScienceEntryDetailProps {
  entry: ScienceEntry;
  byId: ReadonlyMap<string, ScienceEntry>;
  titles: ReadonlyMap<string, string>;
  backlinks: readonly EntryEdge[];
  links: ScienceCallLinks;
  onSelectEntry: (entryId: string) => void;
  className?: string;
}

/**
 * The shared full-detail view for any science-log entry: its complete primary text,
 * every typed field without truncation, clickable call/entry links, and secondary
 * provenance under More.
 */
export function ScienceEntryDetail({
  entry,
  byId,
  titles,
  backlinks,
  links,
  onSelectEntry,
  className,
}: ScienceEntryDetailProps) {
  const nameOf = links.nameOf ?? ((id: string) => entryReference(byId.get(id)));
  const linkedText = (raw: string) => linkEntryText(raw, { byId, nameOf }, onSelectEntry);
  const reference = (id: string) => {
    const target = byId.get(id);
    const elsewhere = target && target.branch !== entry.branch;
    if (!target) return <span key={id}>{entryReference(target)}</span>;
    const branch = elsewhere ? ` (in ${titles.get(target.branch) || target.branch})` : '';
    return (
      <button
        className="min-w-0 max-w-full cursor-pointer text-left font-normal break-words whitespace-normal text-primary underline decoration-primary/40 underline-offset-2 hover:decoration-primary"
        key={id}
        onClick={() => onSelectEntry(id)}
        data-hint={`${entryHoverHint(target, nameOf)}${branch}`}
        type="button"
      >
        {entryReference(target, nameOf)}
        {branch ? <span className="text-muted-foreground">{branch}</span> : null}
      </button>
    );
  };
  // A conclusion's citations sit on its claims; an observation's derivations under Derived from.
  const linked = outgoing(entry).filter(
    (edge) =>
      !(entry.type === 'conclusion' && edge.relation === 'cites') &&
      edge.relation !== 'derived from',
  );
  const rows: Row[] = typeRows(entry, links, reference, linkedText).map(([name, value]) =>
    [name, typeof value === 'string' ? linkedText(value) : value],
  );
  if (entry.type === 'experiment' && entry.status.trim().toLowerCase() === 'awaiting_verdict') {
    rows.push([
      say('Run status'),
      say('Runs have ended; results are waiting to be read until the verdict is recorded.'),
    ]);
  }
  if (entry.type === 'experiment' && entry.status.trim().toLowerCase() === 'unknown') {
    rows.push([say('Run status'), unknownRunHint()]);
  }
  if (entry.status_reason) rows.push([say('Why'), linkedText(statusReason(entry))]);
  if (linked.length) rows.push([say('Based on'), edgeList(linked, (edge) => edge.to, reference)]);
  // Secondary provenance waits behind one quiet disclosure.
  const more: Row[] = [];
  if (backlinks.length) {
    const connections: Row = [say('Used by'), edgeList(backlinks, (edge) => edge.from, reference)];
    if (entry.type === 'experiment') rows.push(connections);
    else more.push(connections);
  }
  if (entry.created_at)
    more.push([
      say('Recorded'),
      <time dateTime={entry.created_at} key="time">
        {formatTime(entry.created_at)}
      </time>,
    ]);
  const sources = entry.type === 'observation' && lineage(entry).length > 0;
  return (
    <div
      className={cn('@container/entry-detail min-w-0', className)}
      data-slot="science-entry-detail"
    >
      <FactGrid label={say('Details of {type}', { type: entryLabel(entry) })} rows={rows} />
      {more.length || sources ? (
        <details className="group/more mt-1.5 min-w-0 text-xs" data-slot="science-entry-more">
          <summary className="flex w-fit cursor-pointer list-none items-center gap-1 leading-[1.375rem] text-muted-foreground hover:text-foreground [&::-webkit-details-marker]:hidden">
            <ChevronRightIcon
              aria-hidden
              className="size-3 motion-safe:transition-transform group-open/more:rotate-90"
            />
            {say('Provenance & connections')}
          </summary>
          {more.length ? (
            <FactGrid
              label={say('More about {type}', { type: entryLabel(entry) })}
              rows={more}
            />
          ) : null}
          {sources ? <ObservationSources entry={entry} links={links} /> : null}
        </details>
      ) : null}
    </div>
  );
}

export interface ScienceEntryDetailPanelProps extends Omit<ScienceEntryDetailProps, 'className'> {
  branches?: readonly ScienceBranch[];
  onClose: () => void;
  onShowInLog?: () => void;
  onTraceThread?: (entryId: string) => void;
  onViewInTranscript?: (entry: ScienceEntry) => void;
}

/**
 * Resizable detail drawer under the Map, Findings and Checks when an entry is selected,
 * rendering the same shared `ScienceEntryDetail` with a draggable top resize grip.
 */
export function ScienceEntryDetailPanel({
  entry,
  branches,
  byId,
  titles,
  backlinks,
  links,
  onSelectEntry,
  onClose,
  onShowInLog,
  onTraceThread,
  onViewInTranscript,
}: ScienceEntryDetailPanelProps) {
  const state = entryState(entry, branches);
  const awaitingVerdict =
    entry.type === 'experiment' && entry.status.trim().toLowerCase() === 'awaiting_verdict';
  const [heightPx, setHeightPx] = useState(240);

  return (
    <section
      aria-label={say('Details of {type}', { type: entryLabel(entry) })}
      className="flex shrink-0 flex-col border-t bg-background"
      data-slot="science-entry-detail-panel"
      style={{ height: `${heightPx}px`, maxHeight: '70%' }}
    >
      <PaneResizeHandle
        grows="up"
        label={say('Resize detail drawer')}
        max={640}
        min={140}
        onReset={() => setHeightPx(240)}
        onResize={setHeightPx}
        orientation="horizontal"
        size={heightPx}
        slot="science-detail-resize"
      />
      <div className="clio-scrollbar min-h-0 flex-1 overflow-auto px-3 py-2.5 sm:px-4" key={entry.id}>
        <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2">
            <EntryKindIcon className="text-muted-foreground" type={entry.type} />
            <span className="text-ui font-semibold text-foreground">
              {entryLabel(entry)}
            </span>
            <ScienceStatus state={state} />
            {awaitingVerdict ? (
              <span className="text-caption text-muted-foreground">
                {say('(runs ended; results waiting for verdict)')}
              </span>
            ) : null}
          </div>
          <div className="flex flex-wrap items-center gap-1">
            {onTraceThread ? (
              <button
                className="inline-flex cursor-pointer items-center gap-1 rounded px-1.5 py-0.5 text-caption text-primary hover:bg-primary/10 focus-visible:ring-2 focus-visible:ring-ring"
                onClick={() => onTraceThread(entry.id)}
                type="button"
              >
                <GitBranchIcon aria-hidden="true" className="size-3" />
                {say('Trace thread')}
              </button>
            ) : null}
            {onShowInLog ? (
              <button
                className="inline-flex cursor-pointer items-center gap-1 rounded px-1.5 py-0.5 text-caption text-muted-foreground hover:bg-hover hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring"
                onClick={onShowInLog}
                type="button"
              >
                <ListIcon aria-hidden="true" className="size-3" />
                {say('Show in Explore')}
              </button>
            ) : null}
            {entry.invocation && onViewInTranscript ? (
              <button
                className="inline-flex cursor-pointer items-center gap-1 rounded px-1.5 py-0.5 text-caption text-muted-foreground hover:bg-hover hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring"
                onClick={() => onViewInTranscript(entry)}
                type="button"
              >
                <MessageSquareTextIcon aria-hidden="true" className="size-3" />
                {say('Show in conversation')}
              </button>
            ) : null}
            <button
              aria-label={say('Close details')}
              className="inline-flex size-6 cursor-pointer items-center justify-center rounded text-muted-foreground hover:bg-hover hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring"
              data-hint={say('Close details')}
              onClick={onClose}
              type="button"
            >
              <CloseIcon aria-hidden="true" className="size-3.5" />
            </button>
          </div>
        </div>
        <ScienceEntryDetail
          backlinks={backlinks}
          byId={byId}
          entry={entry}
          links={links}
          onSelectEntry={onSelectEntry}
          titles={titles}
        />
      </div>
    </section>
  );
}

function FactGrid({ label, rows }: { label: string; rows: readonly Row[] }) {
  if (!rows.length) return null;
  return (
    <dl
      aria-label={label}
      className="grid min-w-0 grid-cols-1 gap-x-3 gap-y-1.5 py-1 font-sans font-normal @[340px]/entry-detail:grid-cols-[minmax(84px,120px)_minmax(0,1fr)]"
    >
      {rows.map(([name, value]) => (
        <Fragment key={name}>
          <dt className="text-meta leading-relaxed font-normal break-words text-muted-foreground">{name}</dt>
          <dd className="min-w-0 text-meta leading-relaxed font-normal break-words whitespace-normal text-foreground [overflow-wrap:anywhere] sm:text-ui">
            {typeof value === 'string' ? (
              <span className="block min-w-0 whitespace-normal">{value}</span>
            ) : (
              value
            )}
          </dd>
        </Fragment>
      ))}
    </dl>
  );
}

function edgeList(
  edges: readonly EntryEdge[],
  target: (edge: EntryEdge) => string,
  reference: (id: string) => ReactNode,
) {
  return (
    <ul className="grid min-w-0 grid-cols-1 gap-1.5">
      {[...new Set(edges.map(target))].map((id) => (
        <li className="min-w-0" key={id}>
          {reference(id)}
        </li>
      ))}
    </ul>
  );
}

function field(entry: ScienceEntry, name: string): string {
  const value = entry.fields[name];
  if (value === undefined || value === null || value === '') return '';
  if (typeof value === 'string') return value;
  if (typeof value === 'object' && !Array.isArray(value)) {
    const pairs = Object.entries(value as Record<string, unknown>)
      .filter(([, v]) => v !== undefined && v !== null && v !== '')
      .map(([k, v]) => `${k}: ${typeof v === 'object' ? JSON.stringify(v) : String(v)}`);
    if (pairs.length) return pairs.join(', ');
  }
  return JSON.stringify(value);
}

function facts(entry: ScienceEntry, pairs: [string, string][]): Row[] {
  return pairs.flatMap(([label, name]) => {
    const value = field(entry, name);
    return value ? [[label, value] as Row] : [];
  });
}

/** Every entry's full primary text and typed facts. */
function typeRows(
  entry: ScienceEntry,
  links: ScienceCallLinks,
  reference: (id: string) => ReactNode,
  linkedText: (raw: string) => ReactNode,
): Row[] {
  switch (entry.type) {
    case 'question': {
      const rows = facts(entry, [
        [say('Statement'), 'statement'],
        [say('Scope'), 'scope'],
      ]);
      const amount = budget(entry.fields['budget']);
      return amount ? [...rows, [say('Budget'), amount]] : rows;
    }
    case 'hypothesis':
      return facts(entry, [
        [say('Claim'), 'claim'],
        [say('Would be disproved if'), 'refuting_prediction'],
        [say('Formula'), 'formula'],
      ]);
    case 'experiment':
      return facts(entry, [
        [say('Title'), 'title'],
        [say('How it was run'), 'method'],
        [say('Planned runs'), 'sample_size'],
      ]);
    case 'check':
      return facts(entry, [
        [say('Statement'), 'statement'],
        [say('Decided by'), 'method'],
        [say('Basis'), 'basis'],
      ]);
    case 'observation': {
      const rows: Row[] = [
        ...facts(entry, [[say('Finding'), 'result']]),
        ...measurementRows(entry, linkedText),
      ];
      const calls = observationCallItems(entry, links);
      if (calls.length) {
        rows.push([
          say('Produced by'),
          <ul className="grid min-w-0 gap-0.5" key="from-calls">
            {calls.map((item) => (
              <li className="min-w-0" key={item.key}>
                {item.node}
              </li>
            ))}
          </ul>,
        ]);
      }
      const derived = derivedFrom(entry);
      if (derived.length) {
        rows.push([
          say('Derived from'),
          <ul className="grid min-w-0 gap-0.5" key="derived-from">
            {derived.map((id) => (
              <li className="min-w-0" key={id}>
                {reference(id)}
              </li>
            ))}
          </ul>,
        ]);
      }
      rows.push(...facts(entry, [[say('Cost'), 'cost']]));
      return rows;
    }
    case 'evidence': {
      const rows = facts(entry, [
        [say('Interpretation'), 'interpretation'],
        [say('Strength'), 'strength'],
        [say('Seed'), 'seed'],
      ]);
      const call = field(entry, 'analysis_call');
      return call
        ? [
            ...rows,
            [
              say('Analysis'),
              <AnalysisCall
                key="analysis"
                links={links}
                reference={call}
                session={entry.session || entry.branch}
              />,
            ],
          ]
        : rows;
    }
    case 'reframe':
      return facts(entry, [[say('Rationale'), 'rationale']]);
    case 'conflict':
      return facts(entry, [[say('Description'), 'description']]);
    case 'conclusion':
      return [
        ...facts(entry, [[say('Answer', {}, 'noun'), 'answer']]),
        [
          say('Claims'),
          <ConclusionClaims entry={entry} key="claims" linkedText={linkedText} links={links} reference={reference} />,
        ],
        ...facts(entry, [
          [say('Confidence'), 'confidence'],
          [say('Caveats'), 'caveats'],
          [say('Not checked'), 'unvalidated'],
        ]),
      ];
    case 'view':
      return facts(entry, [
        [say('Title'), 'title'],
        [say('Purpose'), 'purpose'],
      ]);
    default: {
      const summary = entrySummary(entry);
      return summary ? [[say('Summary'), summary]] : [];
    }
  }
}

/** One measurement as Metric, Value, Conditions and Source rows; several as a scrollable table. */
function measurementRows(entry: ScienceEntry, linkedText: (raw: string) => ReactNode): Row[] {
  const rows = measurements(entry);
  if (!rows.length) return [];
  if (rows.length === 1) {
    const [row] = rows;
    const value = [row!.value, row!.unit].filter(Boolean).join(' ');
    return [
      [say('Metric'), row!.metric],
      [
        say('Value'),
        <span className="tabular-nums" key="value">
          {linkedText(value)}
        </span>,
      ],
      ...(row!.conditions ? [[say('Conditions'), row!.conditions] as Row] : []),
      ...(row!.source ? [[say('Source'), row!.source] as Row] : []),
    ];
  }
  const showConditions = rows.some((row) => row.conditions);
  const showSource = rows.some((row) => row.source);
  return [
    [
      say('Measurements'),
      <div className="clio-scrollbar min-w-0 overflow-x-auto" key="measurements">
        <table className="w-full min-w-0 border-collapse">
          <thead>
            <tr className="text-left text-muted-foreground">
              <th className="pr-3 font-normal" scope="col">
                {say('Metric')}
              </th>
              <th className="pr-3 text-right font-normal" scope="col">
                {say('Value')}
              </th>
              {showConditions ? (
                <th className="pr-3 font-normal" scope="col">
                  {say('Conditions')}
                </th>
              ) : null}
              {showSource ? (
                <th className="font-normal" scope="col">
                  {say('Source')}
                </th>
              ) : null}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr key={index}>
                <td className="pr-3 align-top break-words">{linkedText(row.metric)}</td>
                <td className="pr-3 text-right align-top whitespace-normal tabular-nums">
                  {linkedText([row.value, row.unit].filter(Boolean).join(' '))}
                </td>
                {showConditions ? (
                  <td className="pr-3 align-top break-words text-muted-foreground">
                    {linkedText(row.conditions)}
                  </td>
                ) : null}
                {showSource ? (
                  <td className="align-top break-words text-muted-foreground">{linkedText(row.source)}</td>
                ) : null}
              </tr>
            ))}
          </tbody>
        </table>
      </div>,
    ],
  ];
}

type CallLinkItem = { key: string; label: string; node: ReactNode };

/** Every recorded call behind an observation: `from_calls` merged with `lineage` runs. */
function observationCallItems(entry: ScienceEntry, links: ScienceCallLinks): CallLinkItem[] {
  const scripts = new Map(
    sourceFiles(entry)
      .filter((file) => file.direction === 'script' && file.callId)
      .map((file) => [file.callId, file.path]),
  );
  const lineageById = new Map(
    lineage(entry)
      .filter((row) => row.callId)
      .map((row) => [row.callId, row]),
  );
  const ordered: { callId: string; session: string; label: string }[] = [];
  const seen = new Set<string>();
  const add = (callId: string, session: string) => {
    if (!callId || seen.has(callId)) return;
    seen.add(callId);
    const lin = lineageById.get(callId);
    const script = scripts.get(callId);
    let label: string;
    if (lin) {
      const summary = summarizeCallAction(lin);
      const scriptName = script ? basename(script) : summary.detail;
      label = scriptName ? `${summary.label} (${scriptName})` : summary.label;
    } else if (script) {
      label = `${humanizeToolName('run_python')} (${basename(script)})`;
    } else {
      label = say('Recorded step');
    }
    ordered.push({ callId, session: lin?.session || session, label });
  };
  for (const call of fromCalls(entry)) add(call.callId, call.session);
  for (const row of lineage(entry)) add(row.callId, row.session);
  return ordered.map((item, index): CallLinkItem => {
    const key = `${item.callId}:${index}`;
    const hint = item.label === item.callId ? item.callId : `${item.label} (${item.callId})`;
    const node =
      links.onViewCall && item.session ? (
        <button
          aria-label={say('{label}: view call {callId} in transcript', { label: item.label, callId: item.callId })}
          className="min-w-0 cursor-pointer break-words text-left text-primary underline decoration-primary/40 underline-offset-2 hover:decoration-primary"
          data-hint={hint}
          onClick={() => links.onViewCall!(item.session, item.callId)}
          type="button"
        >
          {item.label}
        </button>
      ) : (
        <span className="min-w-0 break-words font-mono" data-hint={hint}>
          {item.label}
        </span>
      );
    return { key, label: item.label, node };
  });
}

function ConclusionClaims({
  entry,
  links,
  reference,
  linkedText,
}: {
  entry: ScienceEntry;
  links: ScienceCallLinks;
  reference: (id: string) => ReactNode;
  linkedText: (raw: string) => ReactNode;
}) {
  const claims = Array.isArray(entry.fields['claims']) ? entry.fields['claims'] : [];
  return (
    <ol className="grid min-w-0 list-decimal gap-1 pl-4">
      {claims.map((raw, index) => {
        const claim = (raw ?? {}) as Record<string, unknown>;
        const cites = Array.isArray(claim['cites'])
          ? claim['cites'].filter((id): id is string => typeof id === 'string')
          : [];
        return (
          <li className="min-w-0" key={index}>
            <p>{linkedText(String(claim['text'] ?? ''))}</p>
            {cites.length ? (
              <p className="flex min-w-0 flex-wrap gap-x-2">
                <span className="text-muted-foreground">{say('Cites')}</span>
                {cites.map((id) => reference(id))}
              </p>
            ) : null}
            {typeof claim['analysis_call'] === 'string' && claim['analysis_call'] ? (
              <AnalysisCall
                links={links}
                reference={claim['analysis_call']}
                session={entry.session || entry.branch}
              />
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}

function basename(path: string): string {
  return path.split(/[\\/]/).filter(Boolean).at(-1) || path;
}

function budget(value: unknown): string {
  if (!value || typeof value !== 'object') return typeof value === 'string' ? value : '';
  const row = value as Record<string, unknown>;
  return [row['amount'], row['unit']].filter((part) => part !== undefined && part !== '').join(' ');
}

function formatTime(timestamp: string): string {
  const time = new Date(timestamp);
  if (Number.isNaN(time.getTime())) return timestamp;
  return new Intl.DateTimeFormat(formatLocale(), {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(time);
}
