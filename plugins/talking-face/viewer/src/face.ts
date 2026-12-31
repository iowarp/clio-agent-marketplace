import type { createClient } from './anam-sdk';
import { Problem } from './problems';

/** One session with Anam: from Start until it ends, for whatever reason. */

type Client = ReturnType<typeof createClient>;

/** No picture after this long means that none will come. */
const START_SECONDS = 25;

export interface Around {
  /** The `id` of the `<video>` it is shown in. */
  video: string;
  /** Anam did not get the words of this stream. */
  lost: (correlationId: string) => void;
  /** A word from Anam to the person, while the session goes on. */
  warned: (message: string) => void;
  /** It is over, and nobody here ended it. */
  gone: (problem: Problem) => void;
}

export class Face {
  private closed = false;

  private constructor(readonly client: Client) {}

  /**
   * Shows the face.
   *
   * @throws Problem It did not come.
   */
  static async show(token: string, signal: AbortSignal, around: Around): Promise<Face> {
    const { AnamEvent, ConnectionClosedCode, createClient } = await import('./anam-sdk.js');
    signal.throwIfAborted();
    const client = createClient(token, {
      disableInputAudio: true, // CLIO listens, and this page has no microphone
      metrics: { disableClientMetrics: true },
    });
    const face = new Face(client);
    let shown = false;
    const { promise, resolve, reject } = Promise.withResolvers<Face>();
    const failed = (error: unknown) => {
      if (face.closed) return;
      face.close();
      if (shown) around.gone(Problem.of(error));
      else reject(error);
    };
    const late = setTimeout(() => failed(new Problem('no_media')), START_SECONDS * 1000);
    const stopped = () => failed(signal.reason);
    signal.addEventListener('abort', stopped, { once: true });
    client.addListener(AnamEvent.SESSION_READY, () => {
      shown = true;
      resolve(face);
    });
    client.addListener(AnamEvent.MESSAGE_DELIVERY_FAILED, (lost) => around.lost(lost.correlationId));
    client.addListener(AnamEvent.SERVER_WARNING, around.warned);
    client.addListener(AnamEvent.CONNECTION_CLOSED, (code, detail) => {
      const reasons: Partial<Record<typeof code, string>> = {
        [ConnectionClosedCode.WEBRTC_FAILURE]: shown ? 'cut_off' : 'no_media',
        [ConnectionClosedCode.SIGNALLING_CLIENT_CONNECTION_FAILURE]: 'cut_off',
      };
      failed(new Problem(reasons[code] ?? 'ended', detail));
    });
    client.streamToVideoElement(around.video).catch(failed);
    try {
      return await promise;
    } catch (error) {
      throw signal.aborted ? error : Problem.of(error);
    } finally {
      clearTimeout(late);
      signal.removeEventListener('abort', stopped);
    }
  }

  /** Ends the session, so that its minutes stop. Once is enough. */
  close(): void {
    if (this.closed) return;
    this.closed = true;
    this.client
      .stopStreaming()
      .catch((error: unknown) => console.warn('The session did not end cleanly:', error));
  }
}
