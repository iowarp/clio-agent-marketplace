import * as THREE from 'three';
import { MeshFormatError } from './@clio/view-kit-mesh.js';
import { say } from './words';

/**
 * STEP (ISO 10303-21) through OpenCASCADE compiled to WebAssembly (`occt-import-js`, LGPL-2.1).
 * The reader ships unmodified, as files of its own in `occt/` beside the page. They load when the
 * first STEP file opens, in a worker, so the page answers while a part is read.
 */

interface OcctMesh {
  name: string;
  color?: [number, number, number];
  positions: Float32Array;
  index: Uint32Array;
}

interface OcctNode {
  name: string;
  meshes: number[];
  children: OcctNode[];
}

type Answer =
  | { ready: true }
  /** The reader itself did not start. */
  | { unavailable: string }
  | { root: OcctNode; meshes: OcctMesh[] }
  /** Empty: the file is no STEP, and the reader gives no reason. */
  | { failed: string };

const FOLDER = new URL(/* @vite-ignore */ './occt/', import.meta.url).href;

/**
 * The worker's own script. A page without an origin may start one only from a blob, which has no
 * address to load from, so it is given the reader's.
 */
const WORKER = `
const folder = ${JSON.stringify(FOLDER)};
const text = (error) => (error instanceof Error ? error.message : String(error));
const started = new Promise((resolve) => {
  importScripts(folder + 'occt-import-js.js');
  resolve(occtimportjs({ locateFile: (name) => folder + name }));
});
started.then(() => postMessage({ ready: true }), (error) => postMessage({ unavailable: text(error) }));
onmessage = async ({ data }) => {
  const occt = await started;
  try {
    // Millimetres: what CAD tools and slicers measure in.
    const result = occt.ReadStepFile(new Uint8Array(data), { linearUnit: 'millimeter' });
    if (!result.success) return postMessage({ failed: '' });
    const meshes = result.meshes.map(({ name, color, attributes, index }) => ({
      name,
      color,
      positions: Float32Array.from(attributes.position.array),
      index: Uint32Array.from(index.array),
    }));
    postMessage(
      { root: result.root, meshes },
      meshes.flatMap(({ positions, index }) => [positions.buffer, index.buffer]),
    );
  } catch (error) {
    postMessage({ failed: text(error) });
  }
};`;

let reader: Promise<Worker> | undefined;

function startReader(): Promise<Worker> {
  reader ??= new Promise<Worker>((resolve, reject) => {
    const address = URL.createObjectURL(new Blob([WORKER], { type: 'text/javascript' }));
    const worker = new Worker(address);
    const refuse = (why: string) => {
      worker.terminate();
      reader = undefined;
      reject(
        new MeshFormatError(
          'cad_step_reader_unavailable',
          say('The STEP reader could not start here: {reason}', { reason: why }),
        ),
      );
    };
    worker.onmessage = ({ data }: MessageEvent<Answer>) => {
      URL.revokeObjectURL(address);
      if ('unavailable' in data) refuse(data.unavailable);
      else resolve(worker);
    };
    worker.onerror = (event) => refuse(event.message);
  });
  return reader;
}

/** What is in the file, from the worker. One file is read at a time. */
async function read(bytes: Uint8Array): Promise<Exclude<Answer, { ready: true }>> {
  const worker = await startReader();
  return new Promise((resolve) => {
    worker.onmessage = ({ data }: MessageEvent<Exclude<Answer, { ready: true }>>) => resolve(data);
    worker.onerror = (event) => resolve({ failed: event.message });
    // A copy: what is read stays the page's, and a retry has it again.
    const copy = bytes.slice().buffer;
    worker.postMessage(copy, [copy]);
  });
}

/** Each mesh's name from the assembly tree: the nearest named node that holds it. */
function meshNames(root: OcctNode): Map<number, string> {
  const names = new Map<number, string>();
  const visit = (node: OcctNode, inherited: string) => {
    const name = node.name || inherited;
    for (const mesh of node.meshes) names.set(mesh, name);
    for (const child of node.children) visit(child, name);
  };
  visit(root, '');
  return names;
}

/** The STEP's solids as named, coloured meshes, one per part, in millimetres. */
export async function readStep(bytes: Uint8Array): Promise<THREE.Object3D> {
  const answer = await read(bytes);
  if (!('meshes' in answer)) {
    // The reader may be left half-way in a file: the next one gets a new one.
    void reader?.then((worker) => worker.terminate());
    reader = undefined;
    const reason = 'failed' in answer ? answer.failed : '';
    throw reason
      ? new MeshFormatError(
          'cad_step_read_failed',
          say('The STEP file could not be read: {reason}', { reason }),
        )
      : new MeshFormatError('cad_step_invalid', say('The STEP file could not be read.'));
  }
  const names = meshNames(answer.root);
  const group = new THREE.Group();
  answer.meshes.forEach((source, index) => {
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(source.positions, 3));
    geometry.setIndex(new THREE.BufferAttribute(source.index, 1));
    const material = new THREE.MeshStandardMaterial();
    // occt-import-js reports colours in linear RGB, the working space of three's colours.
    if (source.color) material.color.setRGB(...source.color, THREE.LinearSRGBColorSpace);
    const mesh = new THREE.Mesh(geometry, material);
    mesh.name = source.name || names.get(index) || '';
    mesh.userData = { declaredColor: Boolean(source.color) };
    group.add(mesh);
  });
  return group;
}
