import type { Json, View } from './@clio/view-kit.js';

/**
 * Has CLIO keep a value for the page's next load, at once: the reader may open another file right
 * after the change, and the page is gone then. While CLIO takes one, only the newest waits.
 */
export function keeper(view: View, options?: { everywhere?: boolean }): (value: Json) => void {
  let newest: Json | undefined;
  let keeping = false;
  return async (value) => {
    newest = value;
    if (keeping) return;
    keeping = true;
    while (newest !== undefined) {
      const now = newest;
      newest = undefined;
      // What is too much to keep is only not found again.
      await view.remember(now, options).catch(() => undefined);
    }
    keeping = false;
  };
}
