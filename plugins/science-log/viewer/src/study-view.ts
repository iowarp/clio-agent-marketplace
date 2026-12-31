import type { ScienceEntry, ScienceStop, ScienceStudy } from './types';
import { entryLabel, entrySummary, humanizeText, statusReason } from './log-model';
import { plural, say } from './words';

/**
 * The study in the person's words: ideas and results numbered, checks as targets and
 * evidence with their states, the answer, stops and decisions. Everything is read
 * from the log's entries and the facts the log derives for them. Nothing is judged
 * here, and no entry id is ever a name: {@link StudyView.nameOf} names an entry.
 *
 * A run is a recorded call a method is linked to with `ran` (the log's `runs` on the
 * method); a result is an observation entry, what the agent read from a run. A study
 * can hold results with no run and runs with no result yet, so they are counted apart.
 */

export type CheckTone = 'good' | 'bad' | 'warn' | 'muted';

export type CheckStateKey =
  | 'met'
  | 'not_met'
  | 'passed'
  | 'failed'
  | 'mixed'
  | 'inconclusive'
  | 'no_run'
  | 'replaced'
  | 'waived'
  | 'withdrawn';

export interface OutcomeView {
  observation: string;
  value: 'pass' | 'fail' | 'inconclusive';
  hypothesis: string;
  experiment: string;
  at: string;
}

export interface CheckView {
  entry: ScienceEntry;
  id: string;
  statement: string;
  role: 'objective' | 'evidence';
  kind: string;
  method: string;
  basis: string;
  question: string;
  serves: string[];
  state: CheckStateKey;
  results: number;
  passes: number;
  failures: number;
  inconclusive: number;
  declaredAfterRun: boolean;
  changedAfterOutcome: boolean;
  approvedInPlan: boolean;
  outcomes: OutcomeView[];
  /** The check this one replaced, and the one that replaced it. */
  supersedes: string;
  supersededBy: string;
  /** The passing result the answer stands on for this target, when it cites one. */
  citedResult: string;
}

/** An observation entry: what was read from a run, numbered in the order written. */
export interface ResultView {
  entry: ScienceEntry;
  id: string;
  number: number;
  text: string;
  experiment: string;
  idea: string;
  /** The check this result resolved and how, when it resolved one. */
  check: string;
  outcome: OutcomeView['value'] | '';
  /** Which field of the call's result was read as the verdict. */
  outcomeField: string;
}

/** A call a method is linked to with `ran`, as the log lists it on the method. */
export interface RunView {
  /** The call reference, `call:<session>/<call id>`. */
  call: string;
  experiment: string;
  tool: string;
  startedAt: string;
}

export interface IdeaView {
  entry: ScienceEntry;
  id: string;
  number: number;
  claim: string;
  question: string;
  status: string;
  reason: string;
  experiments: ScienceEntry[];
  results: ResultView[];
  arisesFrom: string[];
}

export interface AnswerFacts {
  /** One line for the reader: the idea the cited results sit under and the versions used. */
  line: string;
  sameInputsFailure: boolean;
}

export interface QuestionView {
  entry: ScienceEntry;
  id: string;
  statement: string;
  state: 'open' | 'concluded' | 'replaced';
  ideas: IdeaView[];
  targets: CheckView[];
  evidence: CheckView[];
  /** Checks of this question that were replaced, waived or withdrawn. */
  setAside: CheckView[];
  answer?: ScienceEntry;
  conflicts: ScienceEntry[];
  /** The reframe that replaced this question, when one did. */
  reframe?: ScienceEntry;
  stops: ScienceStop[];
}

export interface StudyHeaderFacts {
  status: 'concluded' | 'needs_you' | 'in_progress';
  targetsMet: number;
  targets: number;
  evidencePassed: number;
  evidence: number;
  notChecked: number;
  openConflicts: number;
}

export interface StudyView {
  questions: QuestionView[];
  /** The question the header and the tab open on: the newest one. */
  current?: QuestionView;
  ideas: Map<string, IdeaView>;
  /** Every run linked to a method, in the order the methods were written. */
  runs: RunView[];
  /** The runs linked to one method. */
  runsOf: (experiment: string) => RunView[];
  results: ResultView[];
  resultById: Map<string, ResultView>;
  checks: Map<string, CheckView>;
  byId: Map<string, ScienceEntry>;
  header: StudyHeaderFacts;
  nameOf: (id: string) => string;
  humanizeText: (raw: string) => string;
}

const text = (value: unknown): string => (typeof value === 'string' ? value.trim() : '');

/** Strip inline markdown markers (`**bold**`, `` `code` ``) for compact single/two-line UI rows. */
export function plainProse(raw: string): string {
  return raw
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/__([^_]+)__/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\s+/g, ' ')
    .trim();
}
const record = (value: unknown): Record<string, unknown> =>
  value && typeof value === 'object' && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
const list = (value: unknown): unknown[] => (Array.isArray(value) ? value : []);
const SET_ASIDE = new Set(['superseded', 'withdrawn']);

export function linksOf(entry: ScienceEntry, relation: string): string[] {
  return entry.links.filter((link) => link.relation === relation).map((link) => link.to);
}

function outcomeOf(entry: ScienceEntry): { value: OutcomeView['value'] | ''; field: string } {
  const outcome = record(entry.fields['outcome']);
  const value = text(outcome['value']);
  return {
    value: value === 'pass' || value === 'fail' || value === 'inconclusive' ? value : '',
    field: text(outcome['field']),
  };
}

/** A result's one line: what it showed, else its measurements, else that it was recorded. */
export function resultText(entry: ScienceEntry): string {
  const result = text(entry.fields['result']);
  if (result) return result;
  const rows = list(entry.fields['measurements']).map(record);
  if (rows.length)
    return rows
      .map((row) => `${text(row['metric'])} ${String(row['value'] ?? '')} ${text(row['unit'])}`.trim())
      .join(', ');
  return entrySummary(entry) || say('Result recorded');
}

/** The runs the log lists on a method: the calls linked to it with `ran`. */
export function runsOfEntry(entry: ScienceEntry): RunView[] {
  return list((entry as Record<string, unknown>)['runs'])
    .map(record)
    .map((run) => ({
      call: text(run['call']),
      experiment: entry.id,
      tool: text(run['tool']),
      startedAt: text(run['started_at']),
    }))
    .filter((run) => run.call);
}

function checkState(check: Omit<CheckView, 'state'>, status: string, concluded: boolean): CheckStateKey {
  if (status === 'superseded') return 'replaced';
  if (status === 'waived') return 'waived';
  if (status === 'withdrawn') return 'withdrawn';
  if (!check.results) return 'no_run';
  if (check.role === 'objective') {
    // After a conclusion a target is met when the answer cites a passing result of it.
    if (concluded) return check.citedResult ? 'met' : 'not_met';
    return check.passes ? 'met' : 'not_met';
  }
  if (check.passes && check.failures) return 'mixed';
  if (check.passes) return 'passed';
  if (check.failures) return 'failed';
  return 'inconclusive';
}

export function checkStateLabel(check: CheckView): string {
  switch (check.state) {
    case 'met':
      return say('Met');
    case 'not_met':
      return say('Not met');
    case 'passed':
      return say('Passed');
    case 'failed':
      return say('Failed');
    case 'mixed':
      return say('{0} passed, {1} failed', { '0': check.passes, '1': check.failures });
    case 'inconclusive':
      return say('Inconclusive');
    case 'no_run':
      return say('No result');
    case 'replaced':
      return say('Replaced');
    case 'waived':
      return say('Waived');
    case 'withdrawn':
      return say('Withdrawn');
  }
}

export function checkTone(state: CheckStateKey): CheckTone {
  if (state === 'met' || state === 'passed') return 'good';
  if (state === 'not_met' || state === 'failed') return 'bad';
  if (state === 'mixed' || state === 'inconclusive' || state === 'waived') return 'warn';
  return 'muted';
}

export function outcomeLabel(value: string): string {
  if (value === 'pass') return say('Passed');
  if (value === 'fail') return say('Failed');
  if (value === 'inconclusive') return say('Inconclusive');
  return say('No outcome');
}

export function verdictLabel(status: string): string {
  switch (status) {
    case 'supported':
      return say('Supported');
    case 'refuted':
      return say('Refuted');
    case 'superseded':
      return say('Replaced');
    case 'open':
    case '':
      return say('Open');
    default:
      return status;
  }
}

export function verdictTone(status: string): CheckTone {
  if (status === 'supported') return 'good';
  if (status === 'refuted') return 'bad';
  return 'muted';
}

/** The stop's reason in plain words. */
export function stopReasonText(stop: ScienceStop): string {
  switch (stop.reason) {
    case 'check_unresolved':
      return say('a check has no result yet');
    case 'objective_unmet':
      return say('a target is not met');
    case 'validation_missing':
      return say('nothing was checked and nothing says so');
    case 'plan_checks_open':
      return say('checks are still open');
    case 'not_approved':
      return say('you said no');
    default:
      return stop.reason.replaceAll('_', ' ');
  }
}

/** What was attempted, as a sentence. */
export function stopTitle(stop: ScienceStop): string {
  if (stop.kind === 'decision') {
    const yes = stop.approved === true;
    switch (stop.attempted) {
      case 'waive':
        return yes ? say('A check was waived') : say('A waive was refused');
      case 'supersede':
        return yes ? say('A check was changed after a result') : say('A change to a check was refused');
      case 'withdraw':
        return yes ? say('A check was withdrawn') : say('A withdrawal was refused');
      default:
        return yes ? say('A change was allowed') : say('A change was refused');
    }
  }
  if (stop.attempted === 'close_plan') return say('The agent tried to close the plan and was stopped');
  return say('The agent tried to conclude and was stopped');
}

/** Who answered a decision, in words. */
export function answeredByText(by: unknown): string {
  const who = record(by);
  if (text(who['kind']) === 'policy') return say('the question policy, with no person present');
  const name = text(who['name']);
  if (name) return name;
  const id = text(who['id']);
  if (!id || id === 'local' || /^human:clio_[0-9a-f]+$/i.test(id)) return say('you');
  return id.startsWith('human:') ? id.slice(6) : id;
}

/** A short name for a check, for a mark on a card: its kind, else its statement cut short. */
export function checkShortName(check: CheckView, limit = 30, format = humanizeText): string {
  const name = format(plainProse(check.kind || check.statement));
  return name.length <= limit ? name : `${name.slice(0, limit - 1).trimEnd()}…`;
}

export function buildStudyView(study: ScienceStudy): StudyView {
  const entries = study.entries.toSorted(
    (a, b) => a.created_at.localeCompare(b.created_at) || a.id.localeCompare(b.id),
  );
  const byId = new Map(entries.map((entry) => [entry.id, entry]));
  const of = (type: ScienceEntry['type']) => entries.filter((entry) => entry.type === type);

  const experiments = of('experiment');
  const ideaOfExperiment = new Map(
    experiments.map((entry) => [entry.id, linksOf(entry, 'hypothesis')[0] ?? '']),
  );

  const runsByExperiment = new Map(experiments.map((entry) => [entry.id, runsOfEntry(entry)]));
  const runs = [
    ...new Map([...runsByExperiment.values()].flat().map((run) => [run.call, run])).values(),
  ];
  const runsOf = (experiment: string): RunView[] => runsByExperiment.get(experiment) ?? [];

  const results: ResultView[] = [];
  for (const entry of of('observation')) {
    if (SET_ASIDE.has(entry.status)) continue;
    const experiment = linksOf(entry, 'experiment')[0] ?? '';
    const outcome = outcomeOf(entry);
    results.push({
      entry,
      id: entry.id,
      number: results.length + 1,
      text: resultText(entry),
      experiment,
      idea: ideaOfExperiment.get(experiment) ?? '',
      check: linksOf(entry, 'check')[0] ?? '',
      outcome: outcome.value,
      outcomeField: outcome.field,
    });
  }
  const resultById = new Map(results.map((result) => [result.id, result]));

  const ideas = new Map<string, IdeaView>();
  for (const [index, entry] of of('hypothesis').entries()) {
    const own = experiments.filter((exp) => ideaOfExperiment.get(exp.id) === entry.id);
    ideas.set(entry.id, {
      entry,
      id: entry.id,
      number: index + 1,
      claim: text(entry.fields['claim']) || entrySummary(entry),
      question: linksOf(entry, 'question')[0] ?? '',
      status: entry.status || 'open',
      reason: statusReason(entry),
      experiments: own,
      results: results.filter((result) => result.idea === entry.id),
      arisesFrom: linksOf(entry, 'arises_from'),
    });
  }

  const conclusions = of('conclusion').filter((entry) => !SET_ASIDE.has(entry.status));
  const answerOf = new Map<string, ScienceEntry>();
  for (const entry of conclusions) {
    const question = linksOf(entry, 'question')[0];
    if (question) answerOf.set(question, entry);
  }
  const reframes = of('reframe').filter((entry) => !SET_ASIDE.has(entry.status));
  const reframeOf = new Map<string, ScienceEntry>();
  for (const entry of reframes) {
    const old = linksOf(entry, 'old_question')[0];
    if (old) reframeOf.set(old, entry);
  }

  const supersededBy = new Map<string, string>();
  for (const entry of of('check'))
    for (const old of linksOf(entry, 'supersedes')) supersededBy.set(old, entry.id);

  const questionOfServed = (id: string): string => {
    const served = byId.get(id);
    if (!served) return '';
    if (served.type === 'question') return served.id;
    if (served.type === 'hypothesis') return linksOf(served, 'question')[0] ?? '';
    if (served.type === 'experiment')
      return ideas.get(ideaOfExperiment.get(served.id) ?? '')?.question ?? '';
    return '';
  };

  const checks = new Map<string, CheckView>();
  for (const entry of of('check')) {
    const derived = record(entry.derived);
    const role = text(entry.fields['role']) === 'evidence' ? 'evidence' : 'objective';
    const serves = linksOf(entry, 'serves');
    const question =
      text(derived['question']) || serves.map(questionOfServed).find(Boolean) || '';
    const outcomes: OutcomeView[] = list(derived['outcomes'])
      .map(record)
      .map((row) => ({
        observation: text(row['observation']),
        value: text(row['value']) as OutcomeView['value'],
        hypothesis: text(row['hypothesis']),
        experiment: text(row['experiment']),
        at: text(row['at']),
      }));
    const answer = answerOf.get(question);
    const target = list(record(answer?.derived)['targets'])
      .map(record)
      .find((row) => text(row['check']) === entry.id);
    const citedResult = text(list(target?.['cited'])[0]);
    const base: Omit<CheckView, 'state'> = {
      entry,
      id: entry.id,
      statement: text(entry.fields['statement']),
      role,
      kind: text(entry.fields['kind']),
      method: text(entry.fields['method']),
      basis: text(entry.fields['basis']),
      question,
      serves,
      results: Number(derived['results'] ?? outcomes.length) || 0,
      passes: Number(derived['passes'] ?? 0) || 0,
      failures: Number(derived['failures'] ?? 0) || 0,
      inconclusive: Number(derived['inconclusive'] ?? 0) || 0,
      declaredAfterRun: derived['declared_after_run'] === true,
      changedAfterOutcome: derived['changed_after_outcome'] === true,
      approvedInPlan: derived['approved_in_plan'] === true,
      outcomes,
      supersedes: linksOf(entry, 'supersedes')[0] ?? '',
      supersededBy: supersededBy.get(entry.id) ?? '',
      citedResult,
    };
    checks.set(entry.id, { ...base, state: checkState(base, entry.status, Boolean(answer)) });
  }

  const conflicts = of('conflict');
  const questionOfEntry = (id: string): string => {
    const entry = byId.get(id);
    if (!entry) return '';
    if (entry.type === 'observation')
      return ideas.get(resultById.get(id)?.idea ?? '')?.question ?? '';
    if (entry.type === 'evidence')
      return linksOf(entry, 'observation').map(questionOfEntry).find(Boolean) ?? '';
    if (entry.type === 'check') return checks.get(id)?.question ?? '';
    if (entry.type === 'conclusion') return linksOf(entry, 'question')[0] ?? '';
    return questionOfServed(id);
  };

  const questionEntries = of('question');
  const questions: QuestionView[] = questionEntries.map((entry) => {
    const own = [...checks.values()].filter((check) => check.question === entry.id);
    const standing = own.filter((check) => check.entry.status === 'open');
    const answer = answerOf.get(entry.id);
    const reframe = reframeOf.get(entry.id);
    return {
      entry,
      id: entry.id,
      statement: text(entry.fields['statement']) || entrySummary(entry),
      state: answer ? 'concluded' : reframe || entry.status === 'superseded' ? 'replaced' : 'open',
      ideas: [...ideas.values()].filter((idea) => idea.question === entry.id),
      targets: standing.filter((check) => check.role === 'objective'),
      evidence: standing.filter((check) => check.role === 'evidence'),
      setAside: own.filter((check) => check.entry.status !== 'open'),
      answer,
      conflicts: conflicts.filter((conflict) =>
        linksOf(conflict, 'between').some((id) => questionOfEntry(id) === entry.id),
      ),
      reframe,
      stops: [],
    };
  });
  const current = questions.at(-1);
  for (const stop of study.stops) {
    const named = stop.checks.map((id) => checks.get(id)?.question).find(Boolean);
    const fromEntry = text((stop as unknown as Record<string, unknown>)['question_entry']);
    const owner =
      questions.find((question) => question.id === (named || fromEntry)) ?? current;
    owner?.stops.push(stop);
  }

  const waiting = study.questions.length > 0;
  const notChecked = list(current?.answer?.fields['unvalidated']).length;
  const header: StudyHeaderFacts = {
    status: waiting ? 'needs_you' : current?.answer ? 'concluded' : 'in_progress',
    targetsMet: current?.targets.filter((check) => check.state === 'met').length ?? 0,
    targets: current?.targets.length ?? 0,
    evidencePassed: current?.evidence.filter((check) => check.state === 'passed').length ?? 0,
    evidence: current?.evidence.length ?? 0,
    notChecked,
    openConflicts: conflicts.filter((conflict) => conflict.status === 'open').length,
  };

  const nameOf = (id: string): string => {
    const result = resultById.get(id);
    if (result) return say('Result {0}', { '0': result.number });
    const idea = ideas.get(id);
    if (idea) return say('Idea {0}', { '0': idea.number });
    const entry = byId.get(id);
    if (!entry) return say('an entry that is no longer in the log');
    // A title can itself refer to another entry, including back to this one.
    const summary = humanizeText(entrySummary(entry), (nested) => {
      const target = byId.get(nested);
      return target ? entryLabel(target) : say('an entry that is no longer in the log');
    });
    switch (entry.type) {
      case 'check':
        return summary ? `${entryLabel(entry)}: ${summary}` : entryLabel(entry);
      case 'question':
        return summary || say('Question');
      case 'conclusion':
        return say('Answer', {}, 'noun');
      case 'reframe':
        return say('Question changed');
      case 'conflict':
        return summary || say('Conflict');
      case 'experiment':
        return summary || say('Method');
      case 'observation':
        return say('A result that was set aside');
      default:
        return summary || say('Entry');
    }
  };

  return {
    questions, current, ideas, runs, runsOf, results, resultById, checks, byId, header, nameOf,
    humanizeText: (raw) => humanizeText(raw, nameOf),
  };
}

/** Where an idea came from, in words: the results that prompted it or the ideas it combines. */
export function originText(view: StudyView, idea: IdeaView): string {
  if (!idea.arisesFrom.length) return '';
  const resultNumbers: string[] = [];
  const ideaNumbers: number[] = [];
  for (const id of idea.arisesFrom) {
    const entry = view.byId.get(id);
    if (!entry) continue;
    if (entry.type === 'hypothesis') {
      const from = view.ideas.get(id);
      if (from) ideaNumbers.push(from.number);
      continue;
    }
    const observations = entry.type === 'evidence' ? linksOf(entry, 'observation') : [id];
    for (const observation of observations) {
      const result = view.resultById.get(observation);
      if (!result) continue;
      const of = view.ideas.get(result.idea);
      resultNumbers.push(
        of ? say('result {0} of idea {1}', { '0': result.number, '1': of.number }) : say('result {0}', { '0': result.number }),
      );
    }
  }
  const parts: string[] = [];
  if (resultNumbers.length) parts.push(say('From {0}', { '0': resultNumbers.join(', ') }));
  if (ideaNumbers.length)
    parts.push(
      plural(ideaNumbers.length, {
        one: `Combines idea ${ideaNumbers.join(', ')}`,
        other: `Combines ideas ${ideaNumbers.join(', ')}`,
      }),
    );
  return parts.join('. ');
}

/** The entries a conclusion's claims cite. */
export function citedIds(answer: ScienceEntry | undefined): string[] {
  if (!answer) return [];
  return list(answer.fields['claims'])
    .map(record)
    .flatMap((claim) => list(claim['cites']).map((id) => String(id)));
}

export interface ClaimView {
  text: string;
  cites: string[];
}

export function claimsOf(answer: ScienceEntry | undefined): ClaimView[] {
  if (!answer) return [];
  return list(answer.fields['claims'])
    .map(record)
    .map((claim) => ({ text: text(claim['text']), cites: list(claim['cites']).map(String) }));
}

export function notCheckedLines(answer: ScienceEntry | undefined): string[] {
  return list(answer?.fields['unvalidated']).map((line) => String(line));
}

/** `result 2` or `results 2, 3`. */
const named = (numbers: readonly number[]) =>
  `${plural(numbers.length, { one: 'result', other: 'results' })} ${numbers.join(', ')}`;

/** The reader's facts about an answer in one line, from what the log derives for it. */
export function answerFacts(view: StudyView, answer: ScienceEntry | undefined): AnswerFacts {
  const derived = record(answer?.derived);
  const targets = list(derived['targets']).map(record);
  const stoodOn = targets.filter((row) => list(row['cited']).length);
  const parts: string[] = [];
  const ideaIds = [...new Set(stoodOn.map((row) => text(row['hypothesis'])).filter(Boolean))];
  const resultNumbers = stoodOn
    .map((row) => view.resultById.get(text(list(row['cited'])[0]))?.number)
    .filter((n): n is number => typeof n === 'number')
    .toSorted((a, b) => a - b);
  if (ideaIds.length === 1 && resultNumbers.length) {
    const idea = view.ideas.get(ideaIds[0] ?? '');
    const verdict = idea ? verdictLabel(idea.status).toLowerCase() : '';
    parts.push(
      idea
        ? say('Met under idea {number} ({verdict}): {results}', {
            number: idea.number,
            verdict,
            results: named(resultNumbers),
          })
        : say('Met on {results}', { results: named(resultNumbers) }),
    );
  } else if (ideaIds.length > 1) {
    const numbers = ideaIds
      .map((id) => view.ideas.get(id)?.number)
      .filter((n): n is number => typeof n === 'number');
    parts.push(say('Targets met under different ideas: {0}', { '0': numbers.join(', ') }));
  }
  for (const artifact of list(derived['artifacts']).map(record)) {
    const versions = list(artifact['versions']).map(record);
    if (versions.length < 2) continue;
    const named = versions
      .map((version, index) => {
        const label = version['version'] ? `v${String(version['version'])}` : say('version {0}', { '0': index + 1 });
        const numbers = list(version['observations'])
          .map((id) => view.resultById.get(String(id))?.number)
          .filter(Boolean)
          .join(', ');
        return numbers ? say('{label} (result {numbers})', { label, numbers }) : label;
      })
      .join(', ');
    parts.push(say('{0} was used in {1} versions: {named}', { '0': text(artifact['artifact']), '1': versions.length, named }));
  }
  const same = stoodOn.some((row) => row['failing_same_inputs'] === true);
  if (same) parts.push(say('A failing result used the same inputs as a result this stands on'));
  const elsewhere = stoodOn.reduce(
    (count, row) =>
      count + list(row['elsewhere']).map(record).filter((o) => text(o['value']) === 'fail').length,
    0,
  );
  if (elsewhere)
    parts.push(
      plural(elsewhere, {
        one: '# result of a target failed under another idea',
        other: '# results of a target failed under other ideas',
      }),
    );
  const conflicts = list(derived['open_conflicts']).length;
  if (conflicts)
    parts.push(
      plural(conflicts, {
        one: '# open conflict touches what this cites',
        other: '# open conflicts touch what this cites',
      }),
    );
  return { line: parts.join('. '), sameInputsFailure: same };
}

export const TONE_TEXT: Record<CheckTone | 'plain', string> = {
  good: 'text-primary',
  bad: 'text-destructive',
  warn: 'text-warning',
  muted: 'text-muted-foreground',
  plain: 'text-muted-foreground',
};

export const TONE_BORDER: Record<CheckTone | 'plain', string> = {
  good: 'border-primary/50',
  bad: 'border-destructive/50',
  warn: 'border-warning/60',
  muted: 'border-border',
  plain: 'border-border',
};

export function toneText(tone: CheckTone | 'plain'): string {
  return TONE_TEXT[tone];
}

/** Explicit lead answer sentence recorded on a conclusion, if any. */
export function explicitAnswerText(answer: ScienceEntry | undefined): string {
  return text(answer?.fields['answer']);
}

/** The answer's opening line: its explicit `answer` field, else the first claim. */
export function answerText(answer: ScienceEntry | undefined): string {
  return explicitAnswerText(answer) || claimsOf(answer)[0]?.text || '';
}

/**
 * Claims shown beneath the lead headline. When `fields.answer` supplies the
 * headline, every claim renders underneath; otherwise `claims[0]` is already
 * the headline and only subsequent claims render as supporting bullets.
 */
export function supportingClaimsOf(
  answer: ScienceEntry | undefined,
): Array<{ claim: ClaimView; index: number }> {
  const all = claimsOf(answer).map((claim, index) => ({ claim, index }));
  return explicitAnswerText(answer) ? all : all.slice(1);
}
