import type { Json, View } from './@clio/view-kit.js';

/**
 * h5web keeps the reader's settings (color map, scales, notation, the tree's width) in the
 * browser's storage, which a plugin's page does not have. This stands in for it and has CLIO keep
 * them, for every file on this device.
 */
export function keepSettings(view: View): void {
  const kept = new Map<string, string>();
  const { settings } = view.context;
  if (settings && typeof settings === 'object' && !Array.isArray(settings))
    for (const [name, value] of Object.entries(settings))
      if (typeof value === 'string') kept.set(name, value);
  // A picture fills its pane until the reader turns h5web's Keep ratio on.
  if (!kept.has('h5web:heatmap'))
    kept.set('h5web:heatmap', JSON.stringify({ state: { keepRatio: false }, version: 12 }));

  let timer: ReturnType<typeof setTimeout> | undefined;
  const keep = () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      const value: Json = Object.fromEntries(kept);
      void view.remember(value, { everywhere: true });
    }, 300);
  };
  const storage: Pick<Storage, 'getItem' | 'setItem' | 'removeItem'> = {
    getItem: (name) => kept.get(name) ?? null,
    setItem: (name, value) => {
      if (kept.get(name) === value) return;
      kept.set(name, value);
      keep();
    },
    removeItem: (name) => {
      if (kept.delete(name)) keep();
    },
  };
  Object.defineProperty(window, 'localStorage', { configurable: true, value: storage });
}
