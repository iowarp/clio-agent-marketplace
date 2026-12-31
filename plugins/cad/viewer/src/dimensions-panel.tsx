import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react';
import { Button, RetryIcon, Slider, ToggleGroup, ToggleGroupItem } from './@clio/view-kit-react.js';
import type { ParsedFeaMesh } from './@clio/view-kit-mesh.js';
import { gettingReady, nameOf, valueText, type Dimension, type Dimensions } from './dimensions';
import { ToolPanel } from './tool-panel';
import { say } from './words';

/** An answer that takes longer is explained. */
const EXPLAIN_AFTER_MS = 1500;

/** What the script says a dimension may be; empty when it says nothing. */
function limits(row: Dimension): string {
  const [low, high] = [row.low, row.high].map((value) =>
    value === null ? '' : valueText(row, value),
  );
  if (low && high) return say('{low} to {high}', { low, high });
  if (low) return say('at least {low}', { low });
  return high ? say('at most {high}', { high }) : '';
}

const within = (row: Dimension, value: number) =>
  Number.isFinite(value) && value >= (row.low ?? -Infinity) && value <= (row.high ?? Infinity);

/** A step the arrow keys take: whole numbers for whole ones, and otherwise a hundredth of the way. */
function stepOf({ low, high, value, whole }: Dimension): number {
  if (whole && (high ?? value) - (low ?? 0) >= 10) return 1;
  const across = low !== null && high !== null ? high - low : Math.abs(value) || 1;
  const size = 10 ** Math.floor(Math.log10(across / 20));
  return whole ? Math.max(1, size) : size;
}

const tidy = (value: number) => Number(value.toPrecision(12));

function DimensionRow({
  row,
  changed,
  onChange,
}: {
  row: Dimension;
  changed: number | undefined;
  onChange: (value: number) => void;
}) {
  const id = useId();
  const value = changed ?? row.value;
  // What is typed or dragged counts when it is let go: each number runs the script.
  const [typed, setTyped] = useState<string>();
  const [dragged, setDragged] = useState<number>();
  const text = typed ?? String(dragged ?? value);
  const wrong = typed !== undefined && !(typed.trim() && within(row, Number(typed)));
  const name = nameOf(row);
  const range = limits(row);
  const commit = () => {
    if (typed === undefined || wrong) return;
    setTyped(undefined);
    if (Number(typed) !== value) onChange(Number(typed));
  };
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Enter') commit();
    if (event.key !== 'Escape' || typed === undefined) return;
    event.preventDefault();
    setTyped(undefined);
  };
  return (
    <li>
      <div className="row">
        <label className="fill name" data-hint={row.name} htmlFor={id}>
          {name}
        </label>
        <input
          aria-describedby={`${id}-about`}
          aria-invalid={wrong}
          className="number"
          id={id}
          max={row.high ?? undefined}
          min={row.low ?? undefined}
          onBlur={commit}
          onChange={(event) => setTyped(event.target.value)}
          onKeyDown={onKeyDown}
          step="any"
          type="number"
          value={text}
        />
        <span className="unit">{row.unit}</span>
      </div>
      {row.low !== null && row.high !== null ? (
        <Slider
          aria-label={name}
          max={row.high}
          min={row.low}
          onValueChange={([next]) => next !== undefined && setDragged(tidy(next))}
          onValueCommit={([next]) => {
            setDragged(undefined);
            if (next !== undefined && tidy(next) !== value) onChange(tidy(next));
          }}
          step={stepOf(row)}
          thumbProps={() => ({
            'aria-label': name,
            'aria-valuetext': valueText(row, dragged ?? value),
          })}
          value={[dragged ?? value]}
        />
      ) : null}
      <p className={wrong ? 'quiet wrong' : 'quiet'} id={`${id}-about`} role={wrong ? 'alert' : undefined}>
        {wrong && range
          ? say('{name} is {range} in the script.', { name, range })
          : [row.label, range].filter(Boolean).join(', ')}
      </p>
      {changed === undefined ? null : (
        <p className="row">
          <span className="fill quiet">
            {say('Was {value}', { value: valueText(row, row.value) })}
          </span>
          <Button
            aria-label={say('Put {name} back', { name })}
            onClick={() => onChange(row.value)}
            size="xs"
            variant="ghost"
          >
            {say('Put back')}
          </Button>
        </p>
      )}
    </li>
  );
}

/** What is being done. The first use downloads CadQuery, which is said once it takes a moment. */
function Waiting({ explain, told, words }: { explain?: boolean; told: string; words: string }) {
  const [long, setLong] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setLong(true), EXPLAIN_AFTER_MS);
    return () => clearTimeout(timer);
  }, []);
  return (
    <div className="stack" role="status">
      <p>{words}</p>
      {told || (long && explain) ? (
        <p className="quiet">{gettingReady()}</p>
      ) : null}
      {told ? <p className="quiet">{told}</p> : null}
    </div>
  );
}

/**
 * Dimensions: the script's named numbers, to change. Each change builds the part again, and what
 * comes out is saved with the script or not.
 */
export function DimensionsPanel({
  dimensions,
  saved,
  onSaved,
  onShowSaved,
}: {
  dimensions: Dimensions;
  /** The part as it is saved is on screen, in place of the one just built. */
  saved: boolean;
  onSaved: (mesh: ParsedFeaMesh, version: string) => void;
  onShowSaved: (saved: boolean) => void;
}) {
  const { change, changes, listed, maySave, mesh, save, setOpen, told, undo, values, work } =
    dimensions;
  const rows = listed?.dimensions ?? [];
  // On a phone the list is longer than the sheet: what came of a change is brought into sight.
  const outcome = useRef<HTMLDivElement>(null);
  const { step } = work;
  useEffect(() => {
    if (step === 'failed') outcome.current?.scrollIntoView({ block: 'end' });
  }, [step]);
  const busy = work.step === 'building' || work.step === 'saving';
  return (
    <ToolPanel onClose={() => setOpen(false)} title={say('Dimensions')}>
      {listed ? (
        <>
          <p className="quiet">
            {rows.length
              ? say('From {script}.', { script: listed.script })
              : say(
                  '{script} has no dimensions to change. A dimension is a number with a name of its own at the top of the script.',
                  { script: listed.script },
                )}
          </p>
          {listed.stale && !changes.length ? (
            <p className="quiet">
              {say('The script was changed since this part was built. A change here builds it as it is now.')}
            </p>
          ) : null}
          <ul className="dimensions">
            {rows.map((row) => (
              <DimensionRow
                changed={values[row.name]}
                key={`${row.name} ${row.value}`}
                onChange={(value) => change(row.name, value)}
                row={row}
              />
            ))}
          </ul>
        </>
      ) : null}
      <div className="outcome" ref={outcome}>
        {work.step === 'reading' && !listed ? (
          <Waiting explain told={told} words={say('Reading the script…')} />
        ) : null}
        {work.step === 'building' ? (
          <Waiting told={told} words={say('Building the part…')} />
        ) : null}
        {work.step === 'saving' ? (
          <p role="status">{say('CLIO shows above what changes. Press Save there.')}</p>
        ) : null}
        {work.step === 'failed' ? (
          <div className="stack" role="alert">
            <p className="wrong">
              {work.doing === 'building'
                ? say('The part could not be built.')
                : work.doing === 'saving'
                  ? say('Nothing was saved.')
                  : say('The dimensions could not be read.')}
            </p>
            <p className="why">{work.why}</p>
            {work.doing === 'saving' ? null : (
              <Button className="at-start" onClick={dimensions.retry} size="xs" variant="outline">
                <RetryIcon aria-hidden="true" className="glyph" />
                {say('Retry')}
              </Button>
            )}
          </div>
        ) : null}
        {mesh && !busy ? (
          <ToggleGroup
            aria-label={say('Which part to show')}
            className="spread"
            onValueChange={(next) => next && onShowSaved(next === 'saved')}
            size="sm"
            type="single"
            value={saved ? 'saved' : 'new'}
            variant="outline"
          >
            <ToggleGroupItem value="new">{say('New part')}</ToggleGroupItem>
            <ToggleGroupItem value="saved">{say('Saved part')}</ToggleGroupItem>
          </ToggleGroup>
        ) : null}
      </div>
      {/* They stay in sight under a long list, on a phone above all. */}
      {changes.length ? (
        <div className="outcome actions">
          <p className="quiet">
            {!maySave
              ? say('This file is read-only, so the new part cannot be saved here.')
              : listed!.variant
                ? say('Saving keeps the new numbers with this part. The script stays as it is.')
                : say('Saving changes the script and the part together.')}
          </p>
          <div className="row">
            <Button
              disabled={!mesh || busy || !maySave}
              onClick={() => void save(onSaved)}
              size="sm"
            >
              {say('Save the part')}
            </Button>
            <Button disabled={work.step === 'saving'} onClick={undo} size="sm" variant="ghost">
              {say('Undo changes')}
            </Button>
          </div>
        </div>
      ) : null}
    </ToolPanel>
  );
}
