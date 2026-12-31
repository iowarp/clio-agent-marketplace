import * as THREE from 'three';
import { useEffect, useState } from 'react';
import type { CadScene } from './scene';
import { say } from './words';

const SIZE = 76;
const RADIUS = 26;
const NAMES = ['X', 'Y', 'Z'] as const;

interface AxisEnd {
  axis: number;
  sign: 1 | -1;
  x: number;
  y: number;
  depth: number;
}

/** Where each axis end of the gizmo sits for the camera's orientation, back to front. */
function axisEnds(view: THREE.Quaternion): AxisEnd[] {
  const toView = view.clone().invert();
  const ends: AxisEnd[] = [];
  for (let axis = 0; axis < 3; axis += 1)
    for (const sign of [1, -1] as const) {
      const v = new THREE.Vector3().setComponent(axis, sign).applyQuaternion(toView);
      ends.push({
        axis,
        sign,
        x: Math.round((SIZE / 2 + v.x * RADIUS) * 10) / 10,
        y: Math.round((SIZE / 2 - v.y * RADIUS) * 10) / 10,
        depth: v.z,
      });
    }
  return ends.sort((a, b) => a.depth - b.depth);
}

/**
 * The axis gizmo: the model's axes as the camera sees them. Each end is a button that
 * looks at the model from that side, so +Z is the top view of a Z-up part.
 */
export function AxisGizmo({
  scene,
  onLook,
}: {
  scene: CadScene;
  onLook: (axis: number, sign: 1 | -1) => void;
}) {
  const [ends, setEnds] = useState(() => axisEnds(scene.viewQuaternion()));
  useEffect(() => {
    let last = '';
    return scene.subscribe(() => {
      const next = axisEnds(scene.viewQuaternion());
      const key = next.map((end) => `${end.x},${end.y}`).join(';');
      if (key !== last) {
        last = key;
        setEnds(next);
      }
    });
  }, [scene]);
  const center = SIZE / 2;
  return (
    <div
      aria-label={say('View from an axis')}
      className="gizmo"
      role="group"
      style={{ width: SIZE, height: SIZE }}
    >
      <svg aria-hidden="true" height={SIZE} width={SIZE}>
        {ends
          .filter((end) => end.sign === 1)
          .map((end) => (
            <line
              key={end.axis}
              stroke="currentColor"
              strokeWidth={1.5}
              x1={center}
              x2={end.x}
              y1={center}
              y2={end.y}
            />
          ))}
      </svg>
      {ends.map((end) => {
        const name = `${end.sign > 0 ? '+' : '−'}${NAMES[end.axis]}`;
        return (
          <button
            aria-label={say('View from {axis}', { axis: name })}
            className={end.sign > 0 ? undefined : 'behind'}
            key={name}
            onClick={() => onLook(end.axis, end.sign)}
            style={{ left: end.x, top: end.y }}
            data-hint={say('View from {axis}', { axis: name })}
            type="button"
          >
            {end.sign > 0 ? NAMES[end.axis] : name}
          </button>
        );
      })}
    </div>
  );
}
