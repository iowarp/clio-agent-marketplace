import type { StudyReportStatus } from './types';
import { AlertTriangleIcon, ArrowLeftIcon, CheckIcon, CircleIcon, FileTextIcon, LoaderCircleIcon } from 'lucide-react';
import { Tooltip, TooltipContent, TooltipTrigger, RetryIcon, cn } from './@clio/view-kit-react.js';
import { formatDuration, useSharedNow } from './local';
import { plural, say } from './words';

export interface ReportProgress {
  report?: StudyReportStatus | null;
  active: boolean;
  startedAt?: number;
  error?: string | null;
  ideas: number;
  runs: number;
  onWrite: () => void;
  onOpen?: (path: string) => void;
  onShowStatus: () => void;
}

const action = 'inline-flex min-h-7 cursor-pointer items-center gap-1.5 rounded-md border border-border bg-card px-2.5 py-1 text-meta hover:bg-hover';

function useReportInfo(progress: ReportProgress) {
  const { active, report, startedAt } = progress;
  const now = useSharedNow(active);
  const elapsed = formatDuration(startedAt ? now - startedAt : 0, 'short');
  const ideas = plural(progress.ideas, { one: '# idea', other: '# ideas' });
  const runs = plural(progress.runs, { one: '# run', other: '# runs' });
  const steps = [
    { phase: 'Read the study and its runs', label: say('Read the study and its runs') },
    { phase: 'Draft the report with citations', label: say('Draft the report with citations') },
    { phase: 'Compile the Checks table from the log', label: say('Compile the Checks table from the log') },
    { phase: 'Save the study report', label: say('Save the study report') },
  ];
  const phase = (report?.writing && report.phase) || 'starting';
  const current = steps.findIndex((step) => step.phase === phase);
  const status = phase === 'starting' ? say('Starting the report writer…')
    : steps[current]?.label ?? say('Writing report…');
  return { elapsed, status, steps, current, summary: say('Synthesizing {ideas} and {runs} into the study report', { ideas, runs }) };
}

export function ReportActions({ progress }: { progress: ReportProgress }) {
  const { active, report, onOpen, onShowStatus, onWrite, error } = progress;
  const { status, summary, elapsed } = useReportInfo(progress);
  return (
    <div className="flex flex-wrap items-center gap-1.5" data-slot="study-report-actions">
      {report?.exists && onOpen ? (
        <button className={action} data-slot="open-report" onClick={() => onOpen(report.path)} type="button">
          <FileTextIcon aria-hidden="true" className="size-3.5" />
          {say('Open report')}
          {report.out_of_date ? <AlertTriangleIcon aria-label={say('Report is out of date')} className="size-3.5 text-warning" /> : null}
        </button>
      ) : null}
      {active || error ? (
        <Tooltip>
          <TooltipTrigger asChild>
            <button
              className={cn(action, error && 'border-destructive/40 text-destructive')}
              data-slot="report-status"
              onClick={onShowStatus}
              type="button"
            >
              {active ? (
                <>
                  <LoaderCircleIcon aria-hidden="true" className="size-3.5 motion-safe:animate-spin" />
                  {say('Writing report…')} <span className="min-w-[7ch] text-right tabular-nums">{elapsed}</span>
                </>
              ) : (
                <><AlertTriangleIcon aria-hidden="true" className="size-3.5" />{say('Report failed')}</>
              )}
            </button>
          </TooltipTrigger>
          <TooltipContent align="end" className="grid max-w-xs gap-1 [overflow-wrap:anywhere]" side="bottom">
            {active ? (
              <>
                <span className="font-medium">{status}</span>
                <span>{summary}</span>
                <span className="tabular-nums">{say('Elapsed: {elapsed}', { elapsed })}</span>
              </>
            ) : null}
            {error ? <span>{error}</span> : null}
          </TooltipContent>
        </Tooltip>
      ) : null}
      {!active && (error || !report?.exists || report.out_of_date) ? (
        <button className={action} data-slot={report?.exists ? 'rewrite-report' : 'write-report'} onClick={onWrite} type="button">
          {error || report?.exists ? <RetryIcon aria-hidden="true" className="size-3.5" /> : <FileTextIcon aria-hidden="true" className="size-3.5" />}
          {error ? say('Retry') : report?.exists ? say('Write again') : say('Write report')}
        </button>
      ) : null}
    </div>
  );
}

export function ReportPreview({
  progress,
  onBack,
}: {
  progress: ReportProgress;
  onBack: () => void;
}) {
  const { report, active, error, onOpen, onWrite } = progress;
  const { elapsed, status, summary, steps, current } = useReportInfo(progress);
  return (
    <section className="clio-scrollbar min-h-0 flex-1 overflow-auto p-4 text-ui [overflow-wrap:anywhere]" data-slot="science-report-preview">
      <div className="mx-auto max-w-xl space-y-3 py-3">
        <button className={action} onClick={onBack} type="button">
          <ArrowLeftIcon aria-hidden="true" className="size-3.5" />
          {say('Science log')}
        </button>
        <h2 className="flex flex-wrap items-center gap-2 text-h3 font-semibold" role="status">
          {active ? (
            <><LoaderCircleIcon aria-hidden="true" className="size-4 text-primary motion-safe:animate-spin" />{status}</>
          ) : error ? say('Report failed') : say('Report ready')}
        </h2>
        {active ? (
          <>
            <p className="leading-relaxed text-muted-foreground">{summary}</p>
            <p className="text-meta tabular-nums">{say('Elapsed: {elapsed}', { elapsed })}</p>
            <ol className="space-y-3 border-t border-border py-4">
              {steps.map(({ phase, label }, index) => (
                <li
                  aria-current={index === current ? 'step' : undefined}
                  className={cn('flex items-start gap-2', index === current ? 'text-primary' : 'text-muted-foreground')}
                  key={phase}
                >
                  {index < current ? <CheckIcon className="mt-0.5 size-4 shrink-0 text-primary" />
                    : <CircleIcon className={cn('mt-1 size-3 shrink-0', index === current && 'fill-current')} />}
                  <span>{label}</span>
                </li>
              ))}
            </ol>
          </>
        ) : null}
        {error ? <p className="whitespace-pre-wrap text-destructive" role="alert">{error}</p> : null}
        <div className="flex flex-wrap gap-2">
          {!active && error ? <button className={action} onClick={onWrite} type="button">{say('Retry')}</button> : null}
          {report?.exists && onOpen ? (
            <button className={action} onClick={() => onOpen(report.path)} type="button">
              <FileTextIcon aria-hidden="true" className="size-3.5" />
              {report.version ? say('Open version {0}', { '0': report.version }) : say('Open report')}
            </button>
          ) : null}
        </div>
      </div>
    </section>
  );
}
