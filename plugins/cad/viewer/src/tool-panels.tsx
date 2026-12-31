import { FlipHorizontal2Icon } from 'lucide-react';
import {
  Button,
  RetryIcon,
  Slider,
  ToggleGroup,
  ToggleGroupItem,
} from './@clio/view-kit-react.js';
import type { PartFacts } from './parts';
import type { PartFocus } from './scene';
import type { SectionAxis, SectionState } from './section';
import { ToolPanel } from './tool-panel';
import { formatBox, formatLength, type LengthUnit } from './units';
import { count, say } from './words';

const AXES: SectionAxis[] = ['x', 'y', 'z'];

/** Section: the axis, where the plane crosses it, and which side is kept. */
export function SectionPanel({
  state,
  range,
  unit,
  onAxis,
  onChange,
  onClose,
}: {
  state: SectionState;
  range: [number, number];
  unit: LengthUnit;
  onAxis: (axis: SectionAxis) => void;
  onChange: (state: SectionState) => void;
  onClose: () => void;
}) {
  const axis = state.axis.toUpperCase();
  const position = formatLength(state.position, unit, 'size');
  return (
    <ToolPanel onClose={onClose} title={say('Section')}>
      <div className="row">
        <ToggleGroup
          aria-label={say('Cut across')}
          onValueChange={(next) => next && onAxis(next as SectionAxis)}
          size="sm"
          type="single"
          value={state.axis}
          variant="outline"
        >
          {AXES.map((value) => (
            <ToggleGroupItem
              aria-label={say('Cut across {axis}', { axis: value.toUpperCase() })}
              key={value}
              value={value}
            >
              {value.toUpperCase()}
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
        <Button
          aria-pressed={state.flipped}
          className="at-end"
          onClick={() => onChange({ ...state, flipped: !state.flipped })}
          size="sm"
          variant={state.flipped ? 'secondary' : 'ghost'}
        >
          <FlipHorizontal2Icon aria-hidden="true" />
          {say('Flip')}
        </Button>
      </div>
      <Slider
        aria-label={say('Section position')}
        max={range[1]}
        min={range[0]}
        onValueChange={([value]) => value !== undefined && onChange({ ...state, position: value })}
        step={Math.max((range[1] - range[0]) / 400, 0.01)}
        thumbProps={() => ({
          'aria-label': say('Section position'),
          'aria-valuetext': say('{axis} at {position}', { axis, position }),
        })}
        value={[state.position]}
      />
      <p className="quiet" role="status">
        {state.flipped
          ? say('Plane at {axis} = {position}, keeping the side above. Cut faces are filled.', {
              axis,
              position,
            })
          : say('Plane at {axis} = {position}, keeping the side below. Cut faces are filled.', {
              axis,
              position,
            })}
      </p>
    </ToolPanel>
  );
}

/** Explode: how far the parts move apart, and back together. */
export function ExplodePanel({
  amount,
  onChange,
  onCommit,
  onClose,
}: {
  amount: number;
  onChange: (amount: number) => void;
  /** The slider is let go (or a key step ends): the view frames the parts. */
  onCommit: (amount: number) => void;
  onClose: () => void;
}) {
  const percent = Math.round(amount * 100);
  return (
    <ToolPanel onClose={onClose} title={say('Exploded view')}>
      <div className="row">
        <Slider
          aria-label={say('Explode distance')}
          className="fill"
          max={100}
          min={0}
          onValueChange={([value]) => value !== undefined && onChange(value / 100)}
          onValueCommit={([value]) => value !== undefined && onCommit(value / 100)}
          step={1}
          thumbProps={() => ({
            'aria-label': say('Explode distance'),
            'aria-valuetext': say('{percent} %', { percent }),
          })}
          value={[percent]}
        />
        <span className="percent">{say('{percent} %', { percent })}</span>
        <Button
          aria-label={say('Put the parts back together')}
          disabled={amount === 0}
          onClick={() => {
            onChange(0);
            onCommit(0);
          }}
          size="icon"
          variant="ghost"
        >
          <RetryIcon aria-hidden="true" className="glyph" />
        </Button>
      </div>
      <p className="quiet">{say("Each part moves out from the assembly's centre.")}</p>
    </ToolPanel>
  );
}

/** The selected part: its name, size and triangles, and how the other parts show. */
export function SelectionPanel({
  part,
  unit,
  focus,
  multipart,
  onFocus,
  onClose,
}: {
  part: PartFacts;
  unit: LengthUnit;
  focus: PartFocus;
  multipart: boolean;
  onFocus: (focus: PartFocus) => void;
  onClose: () => void;
}) {
  return (
    <ToolPanel onClose={onClose} title={say('Selected part')}>
      <div className="stack">
        <span className="name">{part.name || say('Part {number}', { number: part.index + 1 })}</span>
        <span className="quiet">{formatBox(part.size, unit)}</span>
        <span className="quiet">{count(part.triangles, '# triangle', '# triangles')}</span>
      </div>
      {multipart ? (
        <ToggleGroup
          aria-label={say('Other parts')}
          className="spread"
          onValueChange={(next) => next && onFocus(next as PartFocus)}
          size="sm"
          type="single"
          value={focus}
          variant="outline"
        >
          <ToggleGroupItem value="normal">{say('Show all')}</ToggleGroupItem>
          <ToggleGroupItem value="ghost">{say('Ghost others')}</ToggleGroupItem>
          <ToggleGroupItem value="isolate">{say('Isolate')}</ToggleGroupItem>
        </ToggleGroup>
      ) : null}
    </ToolPanel>
  );
}
