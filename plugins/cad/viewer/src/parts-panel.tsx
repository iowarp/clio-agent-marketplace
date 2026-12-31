import * as THREE from 'three';
import { EyeOffIcon } from 'lucide-react';
import type { MeshPart } from './@clio/view-kit-mesh.js';
import { Button, Checkbox } from './@clio/view-kit-react.js';
import { count, say } from './words';

/**
 * The parts list: show or hide each part with its checkbox, select it by its name (as a click on
 * it in the view does). The selected and hidden parts say so in words.
 */
export function PartsList({
  parts,
  colors,
  hidden,
  selected,
  onToggle,
  onShowAll,
  onSelect,
}: {
  parts: readonly MeshPart[];
  colors: Float32Array;
  hidden: ReadonlySet<number>;
  selected: number | undefined;
  onToggle: (index: number) => void;
  onShowAll: () => void;
  onSelect: (index: number | undefined) => void;
}) {
  return (
    <section aria-label={say('Parts')} className="panel parts">
      <div className="panel-title">
        <h3>{count(parts.length, '# part', '# parts')}</h3>
        {hidden.size ? (
          <Button onClick={onShowAll} size="xs" variant="ghost">
            {say('Show all')}
          </Button>
        ) : null}
      </div>
      <ul>
        {parts.map((part, index) => {
          const name = part.name || say('Part {number}', { number: index + 1 });
          const swatch = new THREE.Color().fromArray(colors, part.vertexStart * 3);
          const off = hidden.has(index);
          const isSelected = selected === index;
          return (
            <li data-selected={isSelected || undefined} key={`${index}-${name}`}>
              <Checkbox
                aria-label={off ? say('Show {name}', { name }) : say('Hide {name}', { name })}
                checked={!off}
                onCheckedChange={() => onToggle(index)}
              />
              <span
                aria-hidden="true"
                className="swatch"
                style={{ backgroundColor: `#${swatch.getHexString()}` }}
              />
              <button
                aria-pressed={isSelected}
                data-hint={
                  isSelected ? say('Clear the selection') : say('Select {name}', { name })
                }
                disabled={off}
                onClick={() => onSelect(isSelected ? undefined : index)}
                type="button"
              >
                {name}
              </button>
              {off ? (
                <span className="quiet row">
                  <EyeOffIcon aria-hidden="true" size={12} />
                  {say('Hidden')}
                </span>
              ) : isSelected ? (
                <span className="quiet">{say('Selected')}</span>
              ) : null}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
