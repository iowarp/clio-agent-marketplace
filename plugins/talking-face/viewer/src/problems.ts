import { say } from './words';

/**
 * Why there is no face, as `plugin.py` and Anam's SDK say it. The words are here, because the
 * person reads them in their language.
 */
const PROBLEMS: Record<string, string> = {
  key_missing: 'CLIO has no Anam key yet. Give it under Plugins, on the page of Talking face.',
  not_allowed: 'CLIO may not ask Anam for a session, because you said no. Talking face needs it to start.',
  key_refused: 'Anam does not accept the key. Give another one under Plugins, on the page of Talking face.',
  no_plan: 'This Anam account has no plan yet. Choose one at lab.anam.ai.',
  other_session: 'Another session is open with this Anam key, and your plan allows no more at a time. Stop it, or wait a minute.',
  spend_cap: 'Your Anam account has reached the spending limit you set there.',
  usage_limit: 'The minutes of your Anam plan are used up.',
  busy: 'Anam has no free face now. Try again in a minute.',
  settings_refused: 'Anam did not take the settings. Check the face and the voice under Plugins, on the page of Talking face.',
  unreachable: 'Anam could not be reached.',
  no_media: 'No picture came from Anam. The network may block live video: it needs UDP port 3478, or turn.cloudflare.com on port 443.',
  cut_off: 'The connection to Anam was lost.',
  ended: 'Anam ended the session.',
  failed: 'Anam could not start the face.',
};

const BY_CODE: Record<string, string> = {
  CLIENT_ERROR_CODE_USAGE_LIMIT_REACHED: 'usage_limit',
  CLIENT_ERROR_CODE_SPEND_CAP_REACHED: 'spend_cap',
  CLIENT_ERROR_CODE_VALIDATION_ERROR: 'settings_refused',
  CLIENT_ERROR_CODE_CONFIGURATION_ERROR: 'settings_refused',
  CLIENT_ERROR_CODE_AUTHENTICATION_ERROR: 'key_refused',
  CLIENT_ERROR_CODE_MAX_CONCURRENT_SESSIONS_REACHED: 'other_session',
  CLIENT_ERROR_CODE_SERVICE_BUSY: 'busy',
  CLIENT_ERROR_CODE_NO_PLAN_FOUND: 'no_plan',
};

/** The reasons that leave open what is wrong: the service's own words come after them. */
const OPEN = new Set(['settings_refused', 'unreachable', 'cut_off', 'ended', 'failed']);

/** There is no face, for one of the reasons above. */
export class Problem extends Error {
  constructor(reason: string, detail = '') {
    const words = say(PROBLEMS[reason] ?? PROBLEMS['failed']!);
    super(detail && OPEN.has(reason) ? `${words} (${detail})` : words);
  }

  /** An error of the SDK, or any other, as one of these. */
  static of(error: unknown): Problem {
    if (error instanceof Problem) return error;
    const { code = '', details, message = String(error) } = error as {
      code?: string;
      details?: { cause?: string };
      message?: string;
    };
    return new Problem(BY_CODE[code] ?? 'failed', details?.cause ?? message);
  }
}
