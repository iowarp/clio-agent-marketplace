import { connect, drawView, type Handlers, type Json, type View } from './@clio/view-kit.js';

/**
 * What CLIO asks of the page now. The kit takes its handlers once, when the page connects, before
 * there is a model; the model's view fills them in, and changes them as it draws.
 */
export const asked: Pick<Handlers, 'control' | 'focus' | 'look' | 'export' | 'fileChanged'> = {};

export function connectPage(languageChanged: (locale: string) => void): Promise<View> {
  return connect({
    control: (used) => asked.control?.(used),
    focus: (locator) => asked.focus?.(locator) ?? false,
    look: (how) => (asked.look ? asked.look(how) : drawView(document.body, how)),
    export: (id) => asked.export!(id),
    fileChanged: () => asked.fileChanged?.(),
    context: ({ locale }) => languageChanged(locale),
  });
}

/**
 * Keeps a value for the page's next load, at once: the person may open another file right after
 * the change, and the page is gone then. While CLIO takes one, only the newest waits.
 */
export function keeper(view: View): (value: Json) => void {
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
      await view.remember(now).catch(() => undefined);
    }
    keeping = false;
  };
}
