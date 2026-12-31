import type { MeshFormat } from './@clio/view-kit-mesh.js';

/** The files the viewer opens, by the end of their name. */
const FORMATS: Record<string, MeshFormat> = {
  step: 'step',
  stp: 'step',
  stl: 'stl',
  '3mf': '3mf',
  obj: 'obj',
  ply: 'ply',
  glb: 'glb',
  gltf: 'gltf',
};

export function formatOf(name: string): MeshFormat | undefined {
  return FORMATS[name.split('.').at(-1)!.toLowerCase()];
}

/** A size as CLIO's frame writes it: `9.8 MB`. */
export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const units = ['KB', 'MB', 'GB'];
  let value = bytes / 1024;
  let unit = 0;
  while (value >= 999.95 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value >= 10 ? value.toFixed(1).replace(/\.0$/u, '') : value.toFixed(1)} ${units[unit]}`;
}
