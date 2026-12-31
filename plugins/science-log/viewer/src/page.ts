import { useCallback, useEffect, useMemo, useState } from 'react';
import type { Handlers, View } from './@clio/view-kit.js';
import type { CallRecord, ScienceEntry } from './types';

/** What CLIO asks of the page now. The kit takes its handlers once; the log fills these in. */
export const asked: Pick<Handlers, 'focus' | 'contents'> = {};

/** What the log opens in CLIO. */
export function useOpens(page: View) {
  const onViewCall = useCallback(
    (conversation: string, call: string) => void page.open({ kind: 'conversation', id: conversation, call }),
    [page],
  );
  return useMemo(
    () => ({
      onViewCall,
      onViewInTranscript: (entry: ScienceEntry) => onViewCall(entry.branch, entry.invocation),
      onOpenConversation: (id: string) => void page.open({ kind: 'conversation', id }),
      onOpenFile: (path: string) => void page.open({ kind: 'file', path }),
    }),
    [onViewCall, page],
  );
}

/** What a cited call ran; `undefined` while it is read. */
export function useCall(page: View, conversation: string, ref: string): CallRecord | Error | undefined {
  const [found, setFound] = useState<CallRecord | Error>();
  useEffect(() => {
    let over = false;
    page.data('call', { conversation, ref }).then(
      ({ value }) => over || setFound(value as unknown as CallRecord),
      (error: Error) => over || setFound(error),
    );
    return () => {
      over = true;
    };
  }, [conversation, page, ref]);
  return found;
}
