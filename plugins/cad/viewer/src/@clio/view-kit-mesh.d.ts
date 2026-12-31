/**
 * What this page uses of CLIO's 3D viewport: the readers of mesh files, the camera's framing and
 * controls. The same file has three.js, which the build points `three` at, so there is one.
 */
import type { Camera, Object3D, OrthographicCamera, PerspectiveCamera, Vector3 } from 'three';

export type MeshFormat = 'glb' | 'gltf' | 'obj' | 'stl' | 'ply' | '3mf' | 'step';
export type MeshUpAxis = 'x' | 'y' | 'z';

export interface MeshBounds {
  min: [number, number, number];
  max: [number, number, number];
}

/** One named body: its triangles and vertices in the mesh, and the colour its file declares. */
export interface MeshPart {
  name: string;
  triangleStart: number;
  triangleCount: number;
  vertexStart: number;
  vertexCount: number;
  color?: [number, number, number];
}

export interface ParsedFeaMesh {
  positions: Float32Array<ArrayBuffer>;
  triangles: Uint32Array<ArrayBuffer>;
  bounds: MeshBounds;
  parts?: MeshPart[];
}

export class MeshFormatError extends Error {
  constructor(code: string, message: string);
}

export function parseMeshArtifact(
  bytes: Uint8Array,
  format: MeshFormat,
  readers: { readStep: (bytes: Uint8Array) => Promise<Object3D> },
): Promise<ParsedFeaMesh>;

export class OrbitCameraControls {
  constructor(
    camera: PerspectiveCamera | OrthographicCamera,
    element: HTMLElement,
    changed: () => void,
  );
  readonly target: Vector3;
  setCanvasSize(width: number, height: number): void;
  setUp(up: Vector3): void;
  setCamera(camera: Camera): void;
  update(): void;
  dispose(): void;
}
export function safeOrbitDirection(direction: Vector3, up: Vector3, screenUp?: Vector3): Vector3;
export function fitBoxDistance(
  bounds: MeshBounds,
  direction: Vector3,
  up: Vector3,
  fovDegrees: number,
  aspect: number,
): { center: Vector3; distance: number; radius: number };

export function supportsWebGL(): boolean;
/** The theme's ink, for the edges over the faces. */
export function edgeColorForTheme(): string;
/** The canvas under a heading and a line of detail, as a PNG. */
export function composeSnapshot(
  canvas: HTMLCanvasElement,
  heading: string,
  detail: string,
  legend: undefined,
): Promise<Blob>;
