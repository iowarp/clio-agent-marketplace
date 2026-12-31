import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { Json, View } from './@clio/view-kit.js';
import { cn, StateView, Tabs, TabsContent } from './@clio/view-kit-react.js';
import { RunDrawer, ScienceChecksGrid } from './checks-grid';
import { ScienceFindings } from './findings';
import { HowWeKnow, type TraceStart } from './how-we-know';
import {
  buildStudyIndex,
  EMPTY_SCIENCE_FILTERS,
  filterStudyEntries,
  hasActiveFilters,
  type ScienceFilters,
  type ScienceGroupBy,
} from './log-explorer';
import { ScienceExploreView } from './log-explore';
import {
  StudyFilterBar,
  StudyHeader,
  type ScienceLogMode,
  type ScienceVerticalSpace,
} from './log-filter-bar';
import { backlinks, branchTitle, entryText, studyName } from './log-model';
import { ScienceEntryDetailPanel } from './log-panel';
import type { ScienceCallLinks } from './log-sources';
import { ScienceMap } from './map';
import { PaneResizeHandle } from './marks';
import { asked, useOpens } from './page';
import { ReportPreview, type ReportProgress } from './report';
import { buildStudyView } from './study-view';
import type { ScienceStudy, ScienceView } from './types';
import { plural, say } from './words';

/** Where the log was, kept by CLIO for the page's next load. */
export interface KeptLog {
  mode: ScienceLogMode;
  space: ScienceVerticalSpace;
  collapsed: boolean;
}

export interface LogViewProps {
  study: ScienceStudy;
  view: View;
  /** The entry something links to: each request has its own number. */
  focus?: { id: string; at: number };
  kept?: Partial<KeptLog>;
  onWriteReport: () => Promise<void>;
}

type LogMode = ScienceLogMode;

const MODES: readonly LogMode[] = ['map', 'findings', 'checks', 'explore'];

const TRACE_DEFAULT = 440;
const TRACE_MIN = 280;
const TRACE_MAX = 900;

/** The Science log: Map first, Findings, Checks by runs, and the filterable Explore. */
export function LogView({ study, view: page, focus, kept, onWriteReport }: LogViewProps) {
  const { onViewCall, onViewInTranscript, onOpenFile, onOpenConversation } = useOpens(page);
  const view = useMemo(() => buildStudyView(study), [study]);
  const index = useMemo(() => buildStudyIndex(study, view.nameOf), [study, view.nameOf]);
  const name = view.humanizeText(view.current?.statement || studyName(study));
  const byId = index.byId;
  const titles = useMemo(
    () => new Map(study.branches.map((branch) => [branch.session_id, view.humanizeText(branchTitle(branch))])),
    [study, view],
  );
  const cited = useMemo(() => backlinks(study.entries), [study]);

  const [mode, setModeState] = useState<LogMode>(kept?.mode ?? 'map');
  const setMode = setModeState;
  const [verticalSpace, setVerticalSpace] = useState<ScienceVerticalSpace>(kept?.space ?? 'normal');
  const [headerCollapsed, setHeaderCollapsed] = useState(kept?.collapsed ?? true);
  const toggleHeaderCollapsed = () => setHeaderCollapsed((collapsed) => !collapsed);
  useEffect(() => {
    const now: KeptLog = { mode, space: verticalSpace, collapsed: headerCollapsed };
    void page.remember({ [study.study]: now } as unknown as Json).catch(() => undefined);
  }, [headerCollapsed, mode, page, study.study, verticalSpace]);

  const [selected, setSelected] = useState<string>();
  const [selectedRun, setSelectedRun] = useState<string>();
  const [trace, setTrace] = useState<TraceStart>();
  const [traceWidth, setTraceWidth] = useState(TRACE_DEFAULT);
  const [revealed, setRevealed] = useState<{ id: string; at: number }>();
  const [mapReveal, setMapReveal] = useState<{ id: string; at: number }>();
  const [filters, setFilters] = useState<ScienceFilters>(EMPTY_SCIENCE_FILTERS);
  const [groupBy, setGroupBy] = useState<ScienceGroupBy>('hypothesis');
  const [filtersExpanded, setFiltersExpanded] = useState(false);
  const [showReport, setShowReport] = useState(false);
  const [paneWidth, setPaneWidth] = useState(960);

  const hostRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = hostRef.current;
    if (!el || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver((entries) => {
      const width = entries[0]?.contentRect.width;
      if (width) setPaneWidth(width);
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const filteredEntries = useMemo(
    () => filterStudyEntries(study, index, filters),
    [study, index, filters],
  );

  const entry = selected ? byId.get(selected) : undefined;
  const run = selectedRun ? view.resultById.get(selectedRun) : undefined;

  /** Open an entry's details where the person is; a run that resolved a check opens as a run. */
  const selectEntry = useCallback(
    (id: string) => {
      if (!byId.has(id)) return;
      if (view.resultById.get(id)?.check) {
        setSelected(undefined);
        setSelectedRun((current) => (current === id ? undefined : id));
        return;
      }
      setSelectedRun(undefined);
      setSelected((current) => (current === id ? undefined : id));
    },
    [byId, view.resultById],
  );

  /** Show an entry in Explore, scrolled to and focused. */
  const showInExplore = useCallback(
    (id: string) => {
      if (!byId.has(id)) return;
      setSelectedRun(undefined);
      setSelected(id);
      if (!filteredEntries.some((item) => item.id === id)) setFilters(EMPTY_SCIENCE_FILTERS);
      setRevealed({ id, at: Date.now() });
      setMode('explore');
    },
    [byId, filteredEntries, setMode],
  );

  const showOnMap = useCallback(
    (id: string) => {
      const target = view.resultById.get(id)?.experiment ?? id;
      setMode('map');
      setMapReveal({ id: target, at: Date.now() });
    },
    [setMode, view.resultById],
  );

  useEffect(() => {
    if (!revealed || mode !== 'explore') return;
    const frame = window.requestAnimationFrame(() => {
      const row = hostRef.current?.querySelector('[data-slot="science-inline-detail"]')?.parentElement;
      row?.scrollIntoView?.({ block: 'nearest' });
      row?.querySelector<HTMLElement>('[data-entry-row]')?.focus({ preventScroll: true });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [revealed, mode]);

  /** CLIO opens a dashboard beside this tab; one attached before dashboards were is in its
   *  conversation. */
  const openView = (opened: ScienceView) =>
    opened.artifact_id
      ? void page.open({ kind: 'artifact', id: opened.artifact_id })
      : onOpenConversation(opened.session_id);

  // A link in the conversation, a report or another tab names an entry.
  const requestedEntryId = focus?.id;
  const entryRequest = focus?.at ?? 0;
  const [answeredEntry, setAnsweredEntry] = useState<number>();
  if (
    requestedEntryId &&
    entryRequest !== answeredEntry &&
    byId.has(requestedEntryId)
  ) {
    setAnsweredEntry(entryRequest);
    setShowReport(false);
    const targetEntry = byId.get(requestedEntryId);
    if (targetEntry?.type === 'check') {
      setSelected(undefined);
      setSelectedRun(undefined);
      setTrace({ kind: 'check', check: requestedEntryId });
      if (mode === 'explore') setMode('findings');
    } else if (view.resultById.get(requestedEntryId)?.check) {
      setTrace(undefined);
      setSelected(undefined);
      setSelectedRun(requestedEntryId);
      const nextMode = mode === 'explore' ? 'map' : mode;
      if (nextMode !== mode) setMode(nextMode);
      if (nextMode === 'map') {
        const target = view.resultById.get(requestedEntryId)?.experiment ?? requestedEntryId;
        setMapReveal({ id: target, at: entryRequest });
      }
    } else {
      setTrace(undefined);
      setSelectedRun(undefined);
      setSelected(requestedEntryId);
      const nextMode = mode === 'explore' || mode === 'checks' ? 'map' : mode;
      if (nextMode !== mode) setMode(nextMode);
      if (nextMode === 'map') {
        const target = view.resultById.get(requestedEntryId)?.experiment ?? requestedEntryId;
        setMapReveal({ id: target, at: entryRequest });
      }
    }
  }

  const callLinks: ScienceCallLinks = useMemo(
    () => ({ onViewCall, titles, nameOf: view.nameOf, page }),
    [onViewCall, page, titles, view.nameOf],
  );

  const { report } = study;
  const [click, setClick] = useState<{ at: number; error?: string }>();
  // Until the study says that the writer runs, the click counts.
  const waiting = Boolean(click && !click.error);
  const writeReport = () => {
    setShowReport(true);
    const at = Date.now();
    setClick({ at });
    onWriteReport().then(
      () => setClick(undefined),
      (error: Error) => setClick({ at, error: error.message }),
    );
  };
  const progress: ReportProgress = {
    report,
    active: report.writing || waiting,
    startedAt: report.writing && report.started_at ? Date.parse(report.started_at) : click?.at,
    error: report.writing || waiting ? undefined : click?.error || report.error,
    ideas: view.ideas.size,
    runs: view.runs.length,
    onOpen: onOpenFile,
    onShowStatus: () => setShowReport(true),
    onWrite: writeReport,
  };
  // It opens by itself once it is there, for the person who asked for it here.
  const seen = useRef(report);
  useEffect(() => {
    const before = seen.current;
    seen.current = report;
    if (showReport && before.writing && !report.writing && !report.error) onOpenFile(report.path);
  }, [onOpenFile, report, showReport]);

  // CLIO's frame: what the study holds, and Copy, with what the agent sees of the tab.
  const shownEntry = entry ?? run?.entry;
  useEffect(() => {
    asked.contents = () =>
      (shownEntry ? [shownEntry] : filteredEntries)
        .map((item) => entryText(item, view.nameOf))
        .join('\n\n');
  }, [filteredEntries, shownEntry, view.nameOf]);
  useEffect(() => {
    void page.controls({
      contents: true,
      facts: [
        { text: plural(view.ideas.size, { one: '# idea', other: '# ideas' }) },
        { text: plural(view.runs.length, { one: '# run', other: '# runs' }) },
      ],
    });
  }, [page, view.ideas.size, view.runs.length]);
  useEffect(() => {
    void page.state([
      `Study ${study.study}: ${name}`,
      `Shown: ${showReport ? 'the report being written' : mode}`,
      ...(shownEntry ? [`Selected: ${view.nameOf(shownEntry.id)} (${shownEntry.id})`] : []),
    ]);
    void page.selection(
      shownEntry
        ? {
            label: view.nameOf(shownEntry.id),
            locator: shownEntry.id,
            text: entryText(shownEntry, view.nameOf).slice(0, 4000),
          }
        : null,
    );
  }, [mode, name, page, showReport, shownEntry, study.study, view]);

  const filtersActive = hasActiveFilters(filters);
  const isNarrow = paneWidth < 640;
  const traceOpen = Boolean(trace) && mode !== 'explore';
  const traceMax = Math.max(TRACE_MIN, Math.min(TRACE_MAX, paneWidth - 240));

  return (
    <Tabs
      className="flex h-full min-h-0 min-w-0 flex-col gap-0"
      onValueChange={(value) => {
        const next = MODES.find((candidate) => candidate === value);
        if (next) setMode(next);
      }}
      ref={hostRef}
      value={mode}
    >
      {!showReport ? (
        <StudyHeader
          collapsed={headerCollapsed}
          facts={view.header}
          mode={mode}
          name={name}
          onModeChange={(next) => {
            setMode(next);
          }}
          onOpenView={openView}
          onToggleCollapsed={toggleHeaderCollapsed}
          onVerticalSpaceChange={setVerticalSpace}
          progress={progress}
          verticalSpace={verticalSpace}
          views={study.views}
        />
      ) : null}

      {!showReport && mode === 'explore' ? (
        <StudyFilterBar
          expanded={!isNarrow || filtersExpanded}
          filters={filters}
          filtersActive={filtersActive}
          index={index}
          isNarrow={isNarrow}
          onChange={setFilters}
          onReset={() => setFilters(EMPTY_SCIENCE_FILTERS)}
          onToggleExpanded={() => setFiltersExpanded((v) => !v)}
          resultCount={filteredEntries.length}
          study={study}
          totalCount={study.entries.length}
        />
      ) : null}

      {showReport ? (
        <ReportPreview onBack={() => setShowReport(false)} progress={progress} />
      ) : (
        <div className="flex min-h-0 min-w-0 flex-1 flex-col">
          <div className="relative flex min-h-0 min-w-0 flex-1">
            <div className="flex min-h-0 min-w-0 flex-1 flex-col">
              <TabsContent className="flex min-h-0 min-w-0 flex-1 flex-col" value="map">
                {study.entries.length ? (
                  <ScienceMap
                    onSelectEntry={selectEntry}
                    onSelectStop={() => setMode('findings')}
                    reveal={mapReveal}
                    selected={selected ?? view.resultById.get(selectedRun ?? '')?.experiment}
                    verticalSpace={verticalSpace}
                    view={view}
                  />
                ) : (
                  <StateView kind="empty" title={say('This study has written no entries yet')} />
                )}
              </TabsContent>

              <TabsContent className="min-h-0 min-w-0 flex-1" value="findings">
                {study.entries.length ? (
                  <ScienceFindings
                    onAnswer={(question) =>
                      void page.open({
                        kind: 'question',
                        id: question.handle,
                        conversation: question.session_id,
                      })
                    }
                    onOpenStudy={(row) => onOpenConversation(row.session_id)}
                    onSeeRuns={(checkId) => {
                      setMode('checks');
                      setTrace({ kind: 'check', check: checkId });
                    }}
                    onSelectEntry={selectEntry}
                    onTrace={setTrace}
                    study={study}
                    titles={titles}
                    trace={trace}
                    verticalSpace={verticalSpace}
                    view={view}
                  />
                ) : (
                  <StateView kind="empty" title={say('This study has written no entries yet')} />
                )}
              </TabsContent>

              <TabsContent className="min-h-0 min-w-0 flex-1" value="checks">
                <ScienceChecksGrid
                  onSelectCheck={(checkId) => setTrace({ kind: 'check', check: checkId })}
                  onSelectRun={(runId) => {
                    setSelected(undefined);
                    setSelectedRun(runId);
                  }}
                  selectedRun={selectedRun}
                  stops={study.stops}
                  verticalSpace={verticalSpace}
                  view={view}
                />
              </TabsContent>

              <TabsContent className="clio-scrollbar min-h-0 min-w-0 flex-1 overflow-auto" value="explore">
                <ScienceExploreView
                  backlinksMap={cited}
                  filteredEntries={filteredEntries}
                  groupBy={groupBy}
                  index={index}
                  links={callLinks}
                  onGroupByChange={setGroupBy}
                  onFollowEntry={showInExplore}
                  onSelectEntry={(id) =>
                    setSelected((current) => (current === id ? undefined : id || undefined))
                  }
                  onShowOnMap={showOnMap}
                  onViewInTranscript={onViewInTranscript}
                  selectedEntryId={selected ?? ''}
                  study={study}
                  titles={titles}
                  verticalSpace={verticalSpace}
                />
              </TabsContent>
            </div>
            {traceOpen && trace ? (
              <div
                className={cn(
                  'flex min-h-0 shrink-0',
                  isNarrow && 'absolute inset-0 z-20 bg-background',
                )}
                style={isNarrow ? undefined : { width: Math.min(traceWidth, traceMax) }}
              >
                {isNarrow ? null : (
                  <PaneResizeHandle
                    grows="left"
                    label={say('Resize How we know')}
                    max={traceMax}
                    min={TRACE_MIN}
                    onReset={() => setTraceWidth(TRACE_DEFAULT)}
                    onResize={setTraceWidth}
                    orientation="vertical"
                    size={Math.min(traceWidth, traceMax)}
                    slot="science-trace-resize"
                  />
                )}
                <div className="min-h-0 min-w-0 flex-1">
                  <HowWeKnow
                    links={callLinks}
                    onClose={() => setTrace(undefined)}
                    onSelectEntry={selectEntry}
                    onShowOnMap={showOnMap}
                    start={trace}
                    view={view}
                  />
                </div>
              </div>
            ) : null}
          </div>
          {mode !== 'explore' && run ? (
            <RunDrawer
              onClose={() => setSelectedRun(undefined)}
              onHowWeKnow={(runId) => setTrace({ kind: 'run', run: runId })}
              onSelectEntry={selectEntry}
              onOpenRun={showInExplore}
              onShowInConversation={() => onViewInTranscript(run.entry)}
              onShowOnMap={showOnMap}
              run={run}
              titles={titles}
              view={view}
            />
          ) : mode !== 'explore' && entry ? (
            <ScienceEntryDetailPanel
              backlinks={cited.get(entry.id) ?? []}
              branches={study.branches}
              byId={byId}
              entry={entry}
              links={callLinks}
              onClose={() => setSelected(undefined)}
              onSelectEntry={selectEntry}
              onShowInLog={() => showInExplore(entry.id)}
              onViewInTranscript={onViewInTranscript}
              titles={titles}
            />
          ) : null}
        </div>
      )}
    </Tabs>
  );
}
