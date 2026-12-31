import { connect, talkButton, type Answer, type Context } from './@clio/view-kit.js';
import { Face } from './face';
import { Problem } from './problems';
import { Reader } from './reader';
import { Speech } from './speech';
import { clock, lasting, say, speak } from './words';

/**
 * The tab: a face that reads the agent's answers aloud, a button to talk to CLIO, and the room of
 * the whole view for both. Its rules are here: when a session starts and ends, what is read, and
 * what makes the face fall silent.
 */

const at = <Element extends HTMLElement>(id: string) => document.getElementById(id) as Element;
const [start, enlarge] = [at<HTMLButtonElement>('start'), at<HTMLButtonElement>('enlarge')];
const [status, caption, time] = [at('status'), at('caption'), at('time')];
const thinking = at<HTMLInputElement>('thinking');

const view = await connect({ context: (context) => fit(context) });
speak(view.context.locale);
document.documentElement.lang = view.context.locale;

function fit({ enlarged }: Context): void {
  document.body.dataset['enlarged'] = String(enlarged);
  enlarge.textContent = say(enlarged ? 'Beside the conversation' : 'Full view');
}

// ---- the session -----------------------------------------------------------------------

interface Limits {
  seconds: number;
  idle_seconds: number;
}
type Granted = (Limits & { token: string }) | { problem: string; detail: string };

/** The session, from the press of Start on; none while the face is off. */
interface Session {
  stop: AbortController;
  limits: Limits;
  face?: Face;
  /** When the face came, and when something was last said, on this page's clock. */
  since: number;
  heard: number;
}
let session: Session | undefined;

const speech = new Speech((text) => {
  caption.textContent = text;
});
const now = () => performance.now() / 1000;

function show(state: 'off' | 'starting' | 'on', words: string): void {
  document.body.dataset['state'] = state;
  start.textContent = say({ off: 'Start', starting: 'Cancel', on: 'Stop' }[state]);
  status.textContent = words;
  if (state !== 'on') time.textContent = '';
  void view.state([`The face is ${state}.`, words]);
}

/** Ends the session, if there is one, and says why. */
function end(words: string): void {
  const ending = session;
  session = undefined;
  speech.through(undefined);
  caption.textContent = '';
  ending?.stop.abort();
  ending?.face?.close();
  show('off', words);
}

async function begin(): Promise<void> {
  const mine: Session = {
    stop: new AbortController(),
    limits: { seconds: 0, idle_seconds: 0 },
    since: 0,
    heard: 0,
  };
  session = mine;
  show('starting', say('The face is on its way…'));
  try {
    const { value } = await view.data<Granted>('session');
    if (session !== mine) return;
    if ('problem' in value) throw new Problem(value.problem, value.detail);
    mine.limits = value;
    mine.face = await Face.show(value.token, mine.stop.signal, {
      video: 'face',
      lost: (stream) => speech.lost(stream),
      warned: (message) => {
        status.textContent = message;
      },
      gone: ({ message }) => {
        if (session === mine && !overdue(mine, 5)) end(message);
      },
    });
    if (session !== mine) return mine.face.close();
    mine.since = mine.heard = now();
    show('on', say('It reads what CLIO writes from now on.'));
    speech.through(mine.face.client);
  } catch (error) {
    if (session === mine) end((error as Error).message);
  }
}

/** Ends the session when its time is over; Anam does so too, a little sooner or later. */
function overdue({ limits, since }: Session, early = 0): boolean {
  if (now() - since < limits.seconds - early) return false;
  end(
    say('The face stopped after {time}, the longest a session may be.', {
      time: lasting(limits.seconds),
    }),
  );
  return true;
}

/** The time used, and the two ends a session has by itself. */
function tick(): void {
  if (!session?.face) return;
  const { limits, since } = session;
  if (speech.speaks || listening || writing) session.heard = now();
  if (!speech.speaks) caption.textContent = '';
  const used = now() - since;
  time.textContent = say('{used} of {limit}', {
    used: clock(used),
    limit: clock(limits.seconds),
  });
  if (overdue(session)) return;
  if (now() - session.heard >= limits.idle_seconds)
    end(say('The face stopped after {time} of silence.', { time: lasting(limits.idle_seconds) }));
}

// ---- what is read ----------------------------------------------------------------------

/** The answer that is being written, or was last. */
let answer = { id: '', skipped: true, seen: 0 };
/** It is not whole yet. */
let writing = false;
let text = new Reader();
let thoughts = new Reader();
/** The answer there was when the switch was turned: its thinking so far is not read. */
let turned = '';
let listening = false;
let unfollow: (() => void) | undefined;

/** Words that end like a sentence, when nothing comes after them for a moment, are one: the agent
 * uses a tool now, or thinks. */
const PAUSE_SECONDS = 0.8;
const COMPLETE = /[.!?…:。！？：]["'”’»)\]*_]*\s*$/u;
let pause: ReturnType<typeof setTimeout> | undefined;

function read(written: Answer, paused = false): void {
  clearTimeout(pause);
  if (!written.ended && !paused)
    pause = setTimeout(() => read(written, true), PAUSE_SECONDS * 1000);
  const whole = (words: string) => written.ended || (paused && COMPLETE.test(words));
  writing = !written.ended;
  if (written.id !== answer.id) {
    // One that was whole when it was first seen is an old one.
    answer = { id: written.id, skipped: written.ended, seen: Date.now() };
    text = new Reader();
    thoughts = new Reader();
    if (writing) speech.hush();
  }
  const sentences = text.take(written.text, whole(written.text));
  const thought = thoughts.take(written.thinking, whole(written.thinking));
  const before = written.id === turned;
  turned = '';
  if (!session || answer.skipped || listening) return;
  if (written.text) speech.forgetThoughts();
  else if (!before) speech.say(thought, true);
  speech.say(sentences);
  if (written.ended) speech.finish();
}

function follow(): void {
  unfollow?.();
  turned = answer.id;
  unfollow = view.followAnswer((written) => read(written), {
    thinking: thinking.checked,
    failed: ({ message }) => {
      status.textContent = message;
    },
  });
}

/** The person sent a message: what the face still says is of before. */
let began = '';
view.follow<{ id: string; age: number }>('turn', {}, ({ value: { id, age } }) => {
  const first = !began;
  if (!id || id === began) return;
  began = id;
  // The answer may be there already: this comes about a second after the message.
  if (first || answer.seen > Date.now() - age * 1000) return;
  answer.skipped = true;
  speech.hush();
});

// ---- the page --------------------------------------------------------------------------

for (const element of document.querySelectorAll<HTMLElement>('[data-say]'))
  element.textContent = say(element.textContent!.trim());

const canShow = 'RTCPeerConnection' in window;
start.disabled = !canShow;
start.addEventListener('click', () => {
  if (session) end(say('The face is off.'));
  else void begin();
});
enlarge.addEventListener('click', () => void view.enlarge(!view.context.enlarged));

const { settings } = view.context;
thinking.checked = settings !== null && typeof settings === 'object' && 'thinking' in settings && settings.thinking === true;
thinking.addEventListener('change', () => {
  void view.remember({ thinking: thinking.checked }, { everywhere: true });
  if (!thinking.checked) speech.forgetThoughts();
  follow();
});

/** The answer the person talks about. */
let about = answer;
start.after(
  talkButton(view, {
    words: { talk: say('Talk'), done: say('Done') },
    start: () => {
      listening = true;
      about = answer;
      speech.hush();
    },
    heard: (outcome) => {
      listening = false;
      // What was said is about the answer so far: the rest of it is not read any more.
      if (outcome === 'sent') about.skipped = true;
      if (outcome === 'drafted') status.textContent = say('What you said waits in the message box.');
    },
    failed: (message) => {
      listening = false;
      status.textContent = message;
    },
  }),
);

// Closed, or another conversation: the minutes stop with the page.
addEventListener('pagehide', () => {
  session?.stop.abort();
  session?.face?.close();
});
setInterval(tick, 500);

fit(view.context);
show('off', '');
follow();
if (!canShow) {
  status.textContent = say(
    'This app cannot open live video, which the face needs. Open CLIO in a browser.',
  );
  view.ready();
} else {
  try {
    const { value } = await view.data<Limits>('limits');
    status.textContent = say(
      'Press Start, and a face reads the answers aloud. It stops by itself after {idle} of silence, and after {limit} at the latest.',
      { idle: lasting(value.idle_seconds), limit: lasting(value.seconds) },
    );
  } catch (error) {
    status.textContent = (error as Error).message;
  }
  view.ready();
}
