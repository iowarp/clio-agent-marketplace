import { useEffect, useRef } from 'react';
import { Button, RemoveIcon, ToggleGroup, ToggleGroupItem } from './@clio/view-kit-react.js';
import {
  measurementText,
  snapName,
  type CadMeasureState,
  type Measurement,
  type MeasureMode,
} from './measure-state';
import type { MeasureShape } from './overlays';
import type { Vec3 } from './parts';
import type { CadScene } from './scene';
import { ToolPanel } from './tool-panel';
import { formatNumber, type LengthUnit } from './units';
import { count, say } from './words';

function deltaText(item: Measurement, unit: LengthUnit): string | undefined {
  if (!item.distance) return undefined;
  const [x, y, z] = item.distance.delta.map((value) => formatNumber(value, unit));
  return say('ΔX {x}  ΔY {y}  ΔZ {z}', { x, y, z });
}

/** Where a measurement's label sits: the middle of its line, or the circle's centre. */
function anchorOf(shape: MeasureShape): Vec3 {
  if (shape.circle) return shape.circle.center;
  const [a, b] = shape.points;
  return b ? (a!.map((value, axis) => (value + b[axis]!) / 2) as Vec3) : a!;
}

/** The labels of the measurements, kept on their lines as the camera moves. */
export function MeasureLabels({
  scene,
  measure,
  unit,
}: {
  scene: CadScene;
  measure: CadMeasureState;
  unit: LengthUnit;
}) {
  const labels = useRef(new Map<string, HTMLElement>());
  const { items, hover, shapes } = measure;
  useEffect(() => {
    const place = () => {
      for (const shape of shapes) {
        const element = labels.current.get(shape.id);
        if (!element) continue;
        const at = scene.project(anchorOf(shape));
        element.style.visibility = at ? 'visible' : 'hidden';
        if (at) element.style.transform = `translate(${at[0]}px, ${at[1]}px) translate(-50%, -50%)`;
      }
    };
    place();
    scene.requestRender();
    return scene.subscribe(place);
  }, [shapes, scene]);
  const last = items[items.length - 1];
  return (
    <div aria-hidden="true" className="labels">
      {items.map((item) => (
        <div
          className="label"
          key={item.id}
          ref={(element) => {
            if (element) labels.current.set(item.id, element);
            else labels.current.delete(item.id);
          }}
        >
          {measurementText(item, unit)}
          {item === last && deltaText(item, unit) ? <small>{deltaText(item, unit)}</small> : null}
        </div>
      ))}
      {hover ? (
        <div
          className="snap"
          style={{ transform: `translate(${hover.x - 6}px, ${hover.y - 6}px)` }}
        >
          <span data-kind={hover.kind} />
          <span>{snapName(hover.kind)}</span>
        </div>
      ) : null}
    </div>
  );
}

/** The Measure panel: the kind of measurement, how to take it, and the ones on screen. */
export function MeasurePanel({
  measure,
  unit,
  onClose,
}: {
  measure: CadMeasureState;
  unit: LengthUnit;
  onClose: () => void;
}) {
  const { mode, setMode, items, pending, notice, remove, clear } = measure;
  const hint =
    mode === 'radius'
      ? say('Click a round edge, such as the rim of a hole.')
      : mode === 'angle'
        ? pending
          ? say('Click the second face. Esc cancels.')
          : say('Click two faces.')
        : pending
          ? pending.snap === 'vertex'
            ? say('First point on a vertex. Click the second point; Esc cancels.')
            : pending.snap === 'edge'
              ? say('First point on an edge. Click the second point; Esc cancels.')
              : say('First point on a face. Click the second point; Esc cancels.')
          : say('Click two points. Vertices and edges snap.');
  return (
    <ToolPanel onClose={onClose} title={say('Measure')}>
      <ToggleGroup
        aria-label={say('What to measure')}
        className="spread"
        onValueChange={(next) => next && setMode(next as MeasureMode)}
        size="sm"
        type="single"
        value={mode}
        variant="outline"
      >
        <ToggleGroupItem value="distance">{say('Distance')}</ToggleGroupItem>
        <ToggleGroupItem value="radius">{say('Radius')}</ToggleGroupItem>
        <ToggleGroupItem value="angle">{say('Angle')}</ToggleGroupItem>
      </ToggleGroup>
      <p className="quiet" role="status">
        {notice ?? hint}
      </p>
      {items.length ? (
        <>
          <ul aria-label={say('Measurements')} className="found">
            {items.map((item, index) => {
              const deltas = deltaText(item, unit);
              return (
                <li key={item.id}>
                  <span className="quiet">{index + 1}</span>
                  <span className="stack fill">
                    <span className="name">{measurementText(item, unit)}</span>
                    {deltas ? <span className="quiet">{deltas}</span> : null}
                    {item.snaps.length > 1 ? (
                      <span className="quiet">{item.snaps.map(snapName).join(' → ')}</span>
                    ) : null}
                  </span>
                  <Button
                    aria-label={say('Clear measurement {number}', { number: index + 1 })}
                    className="small-icon"
                    onClick={() => remove(item.id)}
                    size="icon"
                    variant="ghost"
                  >
                    <RemoveIcon aria-hidden="true" />
                  </Button>
                </li>
              );
            })}
          </ul>
          <Button className="at-start" onClick={clear} size="sm" variant="ghost">
            {count(items.length, 'Clear the measurement', 'Clear all # measurements')}
          </Button>
        </>
      ) : null}
    </ToolPanel>
  );
}
