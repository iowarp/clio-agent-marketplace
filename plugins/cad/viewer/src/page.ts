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

/** Unit: ms. */
const KEEP_AFTER_MS = 300;

/** Keeps a value for the page's next load, once it holds still. */
export function keeper(view: View): (value: Json) => void {
  let timer: ReturnType<typeof setTimeout> | undefined;
  return (value) => {
    clearTimeout(timer);
    // What is too much to keep is only not found again.
    timer = setTimeout(() => void view.remember(value).catch(() => undefined), KEEP_AFTER_MS);
  };
}
