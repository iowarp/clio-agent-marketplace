/** What the plugin's data functions give (`ai.iowarp.clio/source/view.py`). */

export interface ScienceLink {
  relation: string;
  to: string;
  by?: string | null;
}

export interface ScienceEntry {
  id: string;
  study: string;
  /** The conversation that wrote it; `session` is the same. */
  branch: string;
  session: string;
  type: string;
  fields: Record<string, unknown>;
  links: ScienceLink[];
  status: string;
  status_reason?: string | null;
  /** Who answered when the change of status needed the person. */
  status_by?: Record<string, unknown> | null;
  status_at?: string | null;
  /** What the log derives: a check's outcomes and facts, a conclusion's checks and targets. */
  derived?: Record<string, unknown> | null;
  created_at: string;
  /** The call that wrote it. */
  invocation: string;
  [more: string]: unknown;
}

export type ScienceEntryType = string;

export interface ScienceBranch {
  session_id: string;
  title: string;
  agent: string;
  relation: string;
  parent_session_id: string;
  fork_of_session_id: string;
  workflow_step: string;
  node_folder: string;
  handle: string;
  task_status: string;
  note: string;
}

/** A dashboard attached to the study. */
export interface ScienceView {
  entry: string;
  session_id: string;
  title: string;
  purpose: string;
  serves: string[];
  created_at: string;
  dashboard_id: string;
  /** Empty when its conversation deleted it, or attached a view of its chat instead. */
  artifact_id: string;
}

/** A write the log refused, or a person's decision on a check. */
export interface ScienceStop {
  id: string;
  kind: 'stop' | 'decision';
  attempted: string;
  reason: string;
  message: string;
  checks: string[];
  approved?: boolean | null;
  answered_by?: Record<string, unknown> | null;
  question: string;
  branch: string;
  at: string;
}

/** What a question of this study starts from in an earlier one. */
export interface ScienceBuildsOn {
  from: string;
  entry: string;
  type: string;
  study: string;
  session_id: string;
  question: string;
  summary: string;
}

/** A question of one of the study's conversations that waits for the person. */
export interface ScienceWaitingQuestion {
  handle: string;
  session_id: string;
  prompt: string;
  options: { label: string; value: string }[];
  check: string;
  asked_at: string;
}

export interface StudyReportStatus {
  path: string;
  exists: boolean;
  writing: boolean;
  version?: number | null;
  started_at?: string | null;
  /** What the writer is doing, in the words of `report.py`. */
  phase?: string | null;
  error?: string | null;
  out_of_date: boolean;
  newer_entries: number;
}

export interface ScienceStudy {
  session_id: string;
  in_study: true;
  study: string;
  root_session_id: string;
  branches: ScienceBranch[];
  entries: ScienceEntry[];
  views: ScienceView[];
  stops: ScienceStop[];
  builds_on: ScienceBuildsOn[];
  questions: ScienceWaitingQuestion[];
  report: StudyReportStatus;
}

export type ScienceLog = ScienceStudy | { session_id: string; in_study: false };

export interface CallFile {
  direction: 'used' | 'generated' | 'script';
  artifact_id: string;
  path: string;
  sha256: string;
  command: string;
}

/** What a cited call ran and where. */
export interface CallRecord {
  environment: Record<string, string>;
  files: CallFile[];
}

/** `call:<conversation>/<id>`, `<conversation>/<id>` or `<id>`, in its parts. */
export function parseCallReference(reference: string): { session: string; callId: string } {
  const text = reference.trim().replace(/^call:/u, '');
  const cut = text.lastIndexOf('/');
  return { session: cut < 0 ? '' : text.slice(0, cut), callId: text.slice(cut + 1) };
}
