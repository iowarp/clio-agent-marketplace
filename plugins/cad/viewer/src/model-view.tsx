import * as THREE from 'three';
import { Rotate3dIcon } from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from 'react';
import {
  drawView,
  prefersReducedMotion,
  type Controls,
  type Json,
  type View,
} from './@clio/view-kit.js';
import {
  composeSnapshot,
  edgeColorForTheme,
  type MeshFormat,
  type ParsedFeaMesh,
} from './@clio/view-kit-mesh.js';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
  IconButton,
  readThemeColor,
  resolveThemeColor,
  useThemeKey,
} from './@clio/view-kit-react.js';
import { dimensionLines, type Dimensions } from './dimensions';
import { DimensionsPanel } from './dimensions-panel';
import { explodeOffsets } from './explode';
import { binaryStl, glbOf } from './export';
import { AxisGizmo } from './gizmo';
import { useCadMeasure, type Measurement, type MeasureMode } from './measure-state';
import { MeasureLabels, MeasurePanel } from './measure-tool';
import {
  groundAxes,
  modelParts,
  partColors,
  standardViewFrame,
  upAxisOf,
  type StandardView,
} from './model';
import { asked } from './page';
import { boxCenter, boxExtent, partFacts, unionBounds, type PartFacts } from './parts';
import { PartsList } from './parts-panel';
import { useCanvasPointer } from './pointer';
import { CadScene, UP_VECTORS, type CameraPose, type PartFocus, type Projection } from './scene';
import {
  axisIndex,
  clampSection,
  defaultSection,
  sectionOutline,
  sectionPlane,
  sectionRange,
  withAxis,
  type SectionState,
} from './section';
import { box, partName, stateLines } from './state-lines';
import { ToolColumn } from './tool-panel';
import { ExplodePanel, SectionPanel, SelectionPanel } from './tool-panels';
import { formatBox, formatHasDeclaredUnits, type LengthUnit, type StoredLengthUnit } from './units';
import { count, say } from './words';

const PALETTE_TOKENS = ['--chart-1', '--chart-2', '--chart-3', '--chart-4', '--chart-5'];
const EXPLODE_OPEN = 0.35;
const EXPLODE_MS = 420;
/** A narrower page, a phone's, starts without the parts list over the model. */
const PARTS_FIT_PX = 480;
/** How long the camera is still before it is reported. */
const CAMERA_STILL_MS = 300;

/** How the person left the view of a file. A page that loads again starts from it. */
export interface KeptView {
  hidden: number[];
  edges: boolean;
  partsOpen: boolean;
  projection: Projection;
  measuring: boolean;
  measureMode: MeasureMode;
  measurements: Measurement[];
  section?: SectionState;
  exploding: boolean;
  explode: number;
  selected?: number;
  focus: PartFocus;
  camera: CameraPose;
}

/** The theme's chart colours as linear RGB, the space three's vertex colours use. */
function themePalette(): [number, number, number][] {
  return PALETTE_TOKENS.map((token) => {
    const color = new THREE.Color().setStyle(resolveThemeColor(`var(${token})`));
    return [color.r, color.g, color.b];
  });
}

/** Keys typed into a field or menu are theirs, not the view's shortcuts. */
function typing(target: EventTarget | null): boolean {
  return (
    target instanceof HTMLElement &&
    Boolean(target.closest('input, textarea, select, [role="menu"], [role="listbox"]'))
  );
}

/** Where a part is, for a link to it. Two parts may have one name, so its number counts. */
const locatorOf = ({ index, name }: PartFacts) => `part ${index + 1}${name ? `: ${name}` : ''}`;

/** The part a link names: by its number while that part still has its name, or else by its name. */
function partAt(facts: readonly PartFacts[], locator: string): number | undefined {
  const [, number, name = ''] = /^part (\d+)(?:: (.*))?$/su.exec(locator) ?? [];
  const at = Number(number) - 1;
  return facts[at]?.name === name ? at : facts.find((part) => name && part.name === name)?.index;
}

/**
 * A model with the usual CAD tools: measure, section, exploded view, part selection, units,
 * projection and an axis gizmo. CLIO's frame has the buttons, the size and the formats.
 */
export function ModelView({
  view,
  mesh: saved,
  dimensions,
  name,
  format,
  kept,
  onKeep,
  onSaved,
}: {
  view: View;
  /** What the open file holds. */
  mesh: ParsedFeaMesh;
  dimensions: Dimensions;
  name: string;
  format: MeshFormat;
  kept?: KeptView;
  onKeep: (now: KeptView) => void;
  /** The person saved the part they changed, and this is it. */
  onSaved: (mesh: ParsedFeaMesh, version: string) => void;
}) {
  // A part with other dimensions stands in for the saved one, and the person can look at both.
  const [showsSaved, setShowsSaved] = useState(false);
  const { mesh: rebuilt } = dimensions;
  const mesh = (!showsSaved && rebuilt) || saved;
  useEffect(() => setShowsSaved(false), [rebuilt]);
  const canvasRef = useRef<HTMLDivElement>(null);
  const [scene, setScene] = useState<CadScene>();
  const theme = useThemeKey();
  const parts = useMemo(() => modelParts(mesh), [mesh]);
  const facts = useMemo(() => partFacts(mesh), [mesh]);
  const multipart = parts.length > 1;
  const up = upAxisOf(format);
  const [hidden, setHidden] = useState<ReadonlySet<number>>(() => new Set(kept?.hidden));
  const [edges, setEdges] = useState(kept?.edges ?? true);
  const [partsOpen, setPartsOpen] = useState(
    () => kept?.partsOpen ?? window.innerWidth >= PARTS_FIT_PX,
  );
  const hasUnits = formatHasDeclaredUnits(format);
  const [storedUnit, setStoredUnit] = useState<StoredLengthUnit>(() =>
    (view.context.settings as { unit?: Json } | undefined)?.unit === 'in' ? 'in' : 'mm',
  );
  const unit: LengthUnit = hasUnits ? storedUnit : 'unitless';
  const [projection, setProjection] = useState<Projection>(kept?.projection ?? 'perspective');
  const [measureOpen, setMeasureOpen] = useState(kept?.measuring ?? false);
  const [section, setSection] = useState(kept?.section);
  const [explodeOpen, setExplodeOpen] = useState(kept?.exploding ?? false);
  const [explode, setExplodeState] = useState(kept?.explode ?? 0);
  const [selectedState, setSelected] = useState(kept?.selected);
  const [focus, setFocus] = useState<PartFocus>(kept?.focus ?? 'normal');
  const [cover, setCover] = useState(0);
  const selected =
    selectedState !== undefined && facts[selectedState] && !hidden.has(selectedState)
      ? selectedState
      : undefined;
  const selectedFacts = selected !== undefined ? facts[selected] : undefined;

  // The palette follows the theme, so it is read again when the theme changes.
  const palette = useMemo(() => (theme ? themePalette() : themePalette()), [theme]);
  const colors = useMemo(() => partColors(mesh, palette), [mesh, palette]);
  const accent = useMemo(() => (theme ? readThemeColor('primary') : ''), [theme]);

  const offsets = useMemo(
    () => explodeOffsets(facts, mesh.bounds, explode, UP_VECTORS[up]),
    [explode, facts, mesh.bounds, up],
  );
  const measure = useCadMeasure(
    scene,
    offsets,
    kept && { mode: kept.measureMode, items: kept.measurements },
  );
  const shownPart = useCallback(
    (index: number) =>
      !hidden.has(index) && (focus !== 'isolate' || selected === undefined || index === selected),
    [focus, hidden, selected],
  );
  // As modelled, and as drawn now (exploded): sizes read the first.
  const assembled = useMemo(() => unionBounds(facts, shownPart), [facts, shownPart]);
  const drawn = useMemo(() => unionBounds(facts, shownPart, offsets), [facts, offsets, shownPart]);
  const size = useMemo(() => boxExtent(assembled ?? mesh.bounds), [assembled, mesh.bounds]);
  const sizeFact = formatBox(size, unit);
  const sectionShown = useMemo(
    () => (section && drawn ? clampSection(section, drawn) : undefined),
    [drawn, section],
  );

  useEffect(() => {
    const container = canvasRef.current;
    if (!container) return;
    const created = new CadScene(container);
    setScene(created);
    return () => {
      setScene(undefined);
      created.dispose();
    };
  }, []);
  const camera = useRef(kept?.camera);
  const drew = useRef<CadScene>(undefined);
  useEffect(() => {
    if (!scene) return;
    // The first model starts whole, from the isometric view, or as the person left it. One that
    // takes its place, with other dimensions, is looked at from where the camera is.
    const pose = drew.current === scene ? scene.pose() : camera.current;
    drew.current = scene;
    scene.setModel(mesh, colors, edgeColorForTheme());
    scene.frameIsometric(mesh.bounds, up);
    if (!pose) return;
    scene.setProjection(projection);
    scene.setPose(pose);
    // Colours follow the theme through setColors below, and the projection its own effect.
  }, [scene, mesh, up]);
  useEffect(() => {
    scene?.setColors(
      colors,
      parts.map((part) => part.vertexStart),
    );
    scene?.setEdgeColor(edgeColorForTheme());
  }, [scene, colors, parts]);
  useEffect(() => scene?.setHidden(hidden), [scene, hidden, mesh]);
  useEffect(() => scene?.setEdgesShown(edges), [scene, edges, mesh]);
  useEffect(() => scene?.setOffsets(offsets), [scene, offsets, mesh]);
  useEffect(
    () => scene?.setSelection(selected, focus, accent),
    [scene, selected, focus, accent, mesh],
  );
  useEffect(() => scene?.setProjection(projection), [scene, projection]);
  useEffect(() => scene?.setViewInset(cover), [scene, cover]);
  useEffect(() => {
    if (!scene) return;
    if (!sectionShown || !drawn) return scene.setSection(undefined, accent);
    scene.setSection(
      {
        ...sectionPlane(sectionShown),
        corners: sectionOutline(sectionShown, drawn),
        center: boxCenter(drawn),
        size: Math.hypot(...boxExtent(drawn)) * 2 + 1,
      },
      accent,
    );
  }, [scene, sectionShown, drawn, accent, mesh]);
  useEffect(
    () => scene?.overlays.setMeasurements(measure.shapes, measure.pendingPoint, accent),
    [scene, measure.shapes, measure.pendingPoint, accent],
  );
  useEffect(() => scene?.requestRender(), [scene, measure.shapes, measure.pending]);

  // Measured on a part that is another now, they would be wrong.
  const measuredOn = useRef(mesh);
  const { clear } = measure;
  useEffect(() => {
    if (measuredOn.current !== mesh) clear();
    measuredOn.current = mesh;
  }, [clear, mesh]);

  // The exploded view eases open and shut, at once when motion is reduced.
  const animation = useRef(0);
  const explodeNow = useRef(explode);
  useEffect(() => {
    explodeNow.current = explode;
  }, [explode]);
  // Once the parts settle (opened, closed or the slider let go), the camera frames them.
  const frameExploded = useCallback(
    (amount: number) => {
      const apart = explodeOffsets(facts, mesh.bounds, amount, UP_VECTORS[up]);
      const bounds = unionBounds(facts, shownPart, apart);
      if (scene && bounds) scene.fit(bounds);
    },
    [facts, mesh.bounds, scene, shownPart, up],
  );
  const explodeTo = (target: number) => {
    cancelAnimationFrame(animation.current);
    if (prefersReducedMotion()) {
      setExplodeState(target);
      frameExploded(target);
      return;
    }
    const from = explodeNow.current;
    const start = performance.now();
    const step = (now: number) => {
      const k = Math.min(1, (now - start) / EXPLODE_MS);
      setExplodeState(from + (target - from) * (1 - (1 - k) ** 3));
      if (k < 1) animation.current = requestAnimationFrame(step);
      else frameExploded(target);
    };
    animation.current = requestAnimationFrame(step);
  };
  const explodeBy = (amount: number) => {
    cancelAnimationFrame(animation.current);
    setExplodeState(amount);
  };
  useEffect(() => () => cancelAnimationFrame(animation.current), []);

  const toggleMeasure = () => {
    if (measureOpen) measure.cancel();
    setMeasureOpen(!measureOpen);
  };
  const toggleSection = () => {
    if (section || !drawn) return setSection(undefined);
    // The first cut runs through the model's long axis: across the narrower plan axis.
    const [w, d] = groundAxes(up);
    const extent = boxExtent(drawn);
    const index = extent[w]! <= extent[d]! ? w : d;
    // Keep the far half, so the cut faces the camera.
    const flipped = (scene?.viewDirection().getComponent(index) ?? 1) < 0;
    setSection({ ...defaultSection(drawn, (['x', 'y', 'z'] as const)[index]!), flipped });
  };
  const toggleExplode = () => {
    if (explodeOpen) explodeTo(0);
    else if (explodeNow.current === 0) explodeTo(EXPLODE_OPEN);
    setExplodeOpen(!explodeOpen);
  };
  const fitView = () => {
    if (scene && drawn) scene.fit(drawn);
  };
  const look = (from: StandardView) => {
    if (!scene || !drawn) return;
    if (from === 'iso') return scene.frameIsometric(drawn, up);
    const frame = standardViewFrame(from, up);
    scene.frameFrom(
      drawn,
      new THREE.Vector3(...frame.direction),
      new THREE.Vector3(...UP_VECTORS[up]),
      new THREE.Vector3(...frame.up),
    );
  };
  const lookAlong = (axis: number, sign: 1 | -1) => {
    if (!scene || !drawn) return;
    // Clicking the side already in view looks from the opposite side, as a view cube does.
    const already = scene.viewDirection().getComponent(axis) * sign > 0.99;
    const direction = new THREE.Vector3().setComponent(axis, already ? -sign : sign);
    const screenUp = axis === axisIndex(up) ? standardViewFrame('top', up).up : UP_VECTORS[up];
    scene.frameFrom(
      drawn,
      direction,
      new THREE.Vector3(...UP_VECTORS[up]),
      new THREE.Vector3(...screenUp),
    );
  };

  useCanvasPointer(canvasRef, {
    onHover: measureOpen ? measure.onHover : undefined,
    onClick: (point) => {
      if (measureOpen) return measure.onClick(point);
      setSelected(scene?.pick(point.x, point.y)?.part);
    },
  });
  const { onHover } = measure;
  useEffect(() => {
    if (!measureOpen) onHover(undefined);
  }, [measureOpen]);

  // Escape ends one thing at a time: a half-made measurement, measuring, the selection. Only one
  // with nothing to end goes on to CLIO. It is read before the menus and the kit read it.
  const escape = useRef<() => boolean>(() => false);
  useEffect(() => {
    escape.current = () => {
      if (measureOpen && measure.cancel()) return true;
      if (measureOpen) setMeasureOpen(false);
      else if (selected !== undefined) setSelected(undefined);
      else return false;
      return true;
    };
  });
  useEffect(() => {
    const onEscape = (event: globalThis.KeyboardEvent) => {
      if (event.key !== 'Escape' || typing(document.activeElement)) return;
      if (escape.current()) event.preventDefault();
    };
    window.addEventListener('keydown', onEscape, true);
    return () => window.removeEventListener('keydown', onEscape, true);
  }, []);
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const { altKey, ctrlKey, metaKey, target } = event;
    if (event.defaultPrevented || altKey || ctrlKey || metaKey || typing(target)) return;
    const keys: Record<string, () => void> = {
      m: toggleMeasure,
      s: toggleSection,
      f: fitView,
      ...(multipart ? { e: toggleExplode } : {}),
    };
    const run = keys[event.key.toLowerCase()];
    if (!run) return;
    event.preventDefault();
    run();
  };

  // What CLIO's frame shows for the view: its buttons, the rows of its menu, the size, the formats.
  const controls: Controls = {
    buttons: [
      ...(dimensions.available
        ? [
            {
              id: 'dimensions',
              label: say('Dimensions'),
              icon: 'pencil',
              pressed: dimensions.open,
            },
          ]
        : []),
      { id: 'measure', label: say('Measure'), icon: 'ruler', pressed: measureOpen },
      { id: 'section', label: say('Section'), icon: 'scissors', pressed: Boolean(section) },
      ...(multipart
        ? [{ id: 'explode', label: say('Explode'), icon: 'boxes', pressed: explodeOpen }]
        : []),
      { id: 'fit', label: say('Fit to view'), icon: 'scan' },
    ],
    menu: [
      {
        id: 'orthographic',
        label: say('Orthographic'),
        icon: 'axis-3d',
        checked: projection === 'orthographic',
      },
      ...(hasUnits
        ? [{ id: 'inches', label: say('Inches'), icon: 'ruler', checked: storedUnit === 'in' }]
        : []),
      { id: 'edges', label: say('Show edges'), icon: 'box', checked: edges },
      ...(multipart
        ? [{ id: 'parts', label: say('Parts list'), icon: 'layers', checked: partsOpen }]
        : []),
    ],
    facts: [sizeFact, ...(multipart ? [count(parts.length, '# part', '# parts')] : [])].map(
      (text) => ({ text }),
    ),
    exports: [
      ...(format === 'stl'
        ? []
        : [
            {
              id: 'stl',
              label: say('STL (binary)'),
              description: say("Every part's triangles, for a slicer"),
            },
          ]),
      ...(format === 'glb'
        ? []
        : [
            {
              id: 'glb',
              label: say('GLB'),
              description: say('The parts with their names and colours, for other 3D viewers'),
            },
          ]),
      { id: 'png', label: say('PNG image of this view') },
    ],
    unsaved: dimensions.changes.length > 0,
  };
  const declared = JSON.stringify(controls);
  useEffect(() => void view.controls(JSON.parse(declared) as Controls), [declared, view]);

  const stem = name.replace(/\.[^.]+$/u, '') || 'model';
  useEffect(() => {
    const used: Record<string, () => void> = {
      dimensions: () => dimensions.setOpen(!dimensions.open),
      measure: toggleMeasure,
      section: toggleSection,
      explode: toggleExplode,
      fit: fitView,
      orthographic: () =>
        setProjection(projection === 'orthographic' ? 'perspective' : 'orthographic'),
      inches: () => {
        const next = storedUnit === 'in' ? 'mm' : 'in';
        setStoredUnit(next);
        void view.remember({ unit: next }, { everywhere: true });
      },
      edges: () => setEdges(!edges),
      parts: () => setPartsOpen(!partsOpen),
    };
    asked.control = ({ id }) => used[id]?.();
    asked.focus = (locator) => {
      const part = partAt(facts, locator);
      if (part === undefined) return false;
      setHidden((off) => new Set([...off].filter((index) => index !== part)));
      setSelected(part);
      return true;
    };
    // The browser clears a WebGL canvas once it has shown it: draw, and take the picture at once.
    asked.look = (how) => {
      scene?.capture();
      return drawView(document.body, how);
    };
    asked.export = async (id) => {
      if (id === 'stl')
        return { name: `${stem}.stl`, mimeType: 'model/stl', bytes: binaryStl(mesh, stem) };
      if (id === 'glb') {
        const bytes = await glbOf(mesh, colors);
        return { name: `${stem}.glb`, mimeType: 'model/gltf-binary', bytes };
      }
      const picture = await composeSnapshot(scene!.capture(), name, sizeFact, undefined);
      return {
        name: `${stem}.png`,
        mimeType: 'image/png',
        bytes: await picture.arrayBuffer(),
      };
    };
  });
  useEffect(() => {
    // With the scene the model is drawn, so the frame's loading state can go.
    if (scene) view.ready();
    return () => {
      asked.control = asked.focus = asked.look = asked.export = undefined;
    };
  }, [scene, view]);

  // What the agent reads of the view, and what the page keeps of it. The camera moves without a
  // render, so once it is still that is one.
  const [cameraMoves, setCameraMoves] = useState(0);
  useEffect(() => {
    if (!scene) return;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const unsubscribe = scene.subscribe(() => {
      clearTimeout(timer);
      timer = setTimeout(() => setCameraMoves((moves) => moves + 1), CAMERA_STILL_MS);
    });
    return () => {
      clearTimeout(timer);
      unsubscribe();
    };
  }, [scene]);
  const lines = useRef('');
  useEffect(() => {
    if (!scene) return;
    const now = stateLines({
      name,
      up,
      unit,
      projection,
      viewDirection: scene.viewDirection().toArray(),
      facts,
      hidden,
      size,
      section: sectionShown,
      explode,
      selected,
      focus,
      measurements: measure.items,
      measuring: Boolean(measure.pending),
      dimensions: dimensionLines(dimensions),
    });
    if (now.join('\n') !== lines.current) void view.state(now);
    lines.current = now.join('\n');
    onKeep({
      hidden: [...hidden],
      edges,
      partsOpen,
      projection,
      measuring: measureOpen,
      measureMode: measure.mode,
      measurements: measure.items,
      section,
      exploding: explodeOpen,
      explode,
      selected,
      focus,
      camera: scene.pose(),
    });
  }, [
    cameraMoves,
    dimensions,
    edges,
    explode,
    explodeOpen,
    facts,
    focus,
    hidden,
    measure.items,
    measure.mode,
    measure.pending,
    measureOpen,
    name,
    onKeep,
    partsOpen,
    projection,
    scene,
    section,
    sectionShown,
    selected,
    size,
    unit,
    up,
    view,
  ]);
  useEffect(() => {
    if (!selectedFacts) return void view.selection(null);
    const label = partName(facts, selectedFacts.index);
    void view.selection({
      label: label.slice(0, 80),
      locator: locatorOf(selectedFacts),
      text: `The part ${label} of ${name}: ${box(selectedFacts.size, unit)}, ${selectedFacts.triangles} triangles`,
    });
  }, [facts, name, selectedFacts, unit, view]);

  const toggleHidden = (index: number) =>
    setHidden((current) => {
      const next = new Set(current);
      if (!next.delete(index)) next.add(index);
      return next;
    });
  const standard: [StandardView, string][] = [
    ['iso', say('Isometric')],
    ['top', say('Top')],
    ['front', say('Front')],
    ['right', say('Right')],
  ];
  const dimensionsShown = dimensions.open && dimensions.available;
  const anyPanel =
    dimensionsShown || measureOpen || Boolean(section) || explodeOpen || Boolean(selectedFacts);
  return (
    <div className="view" onKeyDown={onKeyDown}>
      <div
        ref={canvasRef}
        aria-label={say(
          '3D view of {name}, {size}. Drag to orbit, right-drag to pan, scroll or pinch to zoom. Click a part to select it. Keys: M measure, S section, E explode, F fit, Esc cancel.',
          { name, size: sizeFact },
        )}
        className="canvas"
        data-measuring={measureOpen || undefined}
        onPointerDown={() => canvasRef.current?.focus({ preventScroll: true })}
        role="application"
        tabIndex={0}
      />
      {scene ? <MeasureLabels measure={measure} scene={scene} unit={unit} /> : null}
      {/* CLIO's frame folds its facts away when it is narrow; the size stays here. */}
      {anyPanel ? null : <p className="size">{sizeFact}</p>}
      {multipart && partsOpen ? (
        <PartsList
          colors={colors}
          hidden={hidden}
          onSelect={setSelected}
          onShowAll={() => setHidden(new Set())}
          onToggle={toggleHidden}
          parts={parts}
          selected={selected}
        />
      ) : null}
      {scene ? (
        <div className="turning">
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <IconButton
                icon={<Rotate3dIcon aria-hidden="true" />}
                label={say('Standard views')}
                variant="ghost"
              />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              {standard.map(([from, label]) => (
                <DropdownMenuItem key={from} onSelect={() => look(from)}>
                  {label}
                </DropdownMenuItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenu>
          <AxisGizmo onLook={lookAlong} scene={scene} />
        </div>
      ) : null}
      {anyPanel ? (
        <ToolColumn onCover={setCover}>
          {dimensionsShown ? (
            <DimensionsPanel
              dimensions={dimensions}
              onSaved={onSaved}
              onShowSaved={setShowsSaved}
              saved={showsSaved}
            />
          ) : null}
          {selectedFacts ? (
            <SelectionPanel
              focus={focus}
              multipart={multipart}
              onClose={() => setSelected(undefined)}
              onFocus={setFocus}
              part={selectedFacts}
              unit={unit}
            />
          ) : null}
          {measureOpen ? (
            <MeasurePanel measure={measure} onClose={toggleMeasure} unit={unit} />
          ) : null}
          {sectionShown && drawn ? (
            <SectionPanel
              onAxis={(axis) => setSection(withAxis(sectionShown, axis, drawn))}
              onChange={setSection}
              onClose={() => setSection(undefined)}
              range={sectionRange(drawn, sectionShown.axis)}
              state={sectionShown}
              unit={unit}
            />
          ) : null}
          {explodeOpen ? (
            <ExplodePanel
              amount={explode}
              onChange={explodeBy}
              onClose={toggleExplode}
              onCommit={frameExploded}
            />
          ) : null}
        </ToolColumn>
      ) : null}
    </div>
  );
}
