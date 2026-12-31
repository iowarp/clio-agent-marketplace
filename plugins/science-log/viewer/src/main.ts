import './study.css';

import { connect, drawView, type View } from './@clio/view-kit.js';
import { asked } from './page';
import { speak } from './words';

/** Loads the page's own code once the person's language is known: its texts are made with it. */
async function open(): Promise<void> {
  let entry = '';
  const view: View = await connect({
    focus: (locator) => {
      entry = locator;
      return asked.focus?.(locator) ?? true;
    },
    contents: () => asked.contents?.() ?? '',
    look: (how) => drawView(document.body, how),
    context: ({ locale }) => {
      if (locale !== view.context.locale) location.reload();
    },
  });
  speak(view.context.locale);
  document.documentElement.lang = view.context.locale;
  const { draw } = await import('./study');
  draw(document.getElementById('root')!, view, entry || view.context.locator);
}

void open();
