import { useCallback, useEffect, useMemo, useState } from 'react';
import type { Handlers, View } from './@clio/view-kit.js';
import type { CallRecord, ScienceEntry } from './types';
import { say } from './words';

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

/** Whether this is, or is drawn for, the copy of the page in an exported conversation. */
export const isSavedCopy = (page: View): boolean => !page.offers('tools/call');

/** Every call the study cites, by its id, in one read: the one a saved copy keeps. */
export const readCalls = async (page: View): Promise<Record<string, CallRecord>> =>
  (await page.data('calls')).value as unknown as Record<string, CallRecord>;

async function readCall(page: View, conversation: string, ref: string): Promise<CallRecord> {
  if (!isSavedCopy(page))
    return (await page.data('call', { conversation, ref })).value as unknown as CallRecord;
  const found = (await readCalls(page))[ref.split('/').at(-1)!];
  if (!found) throw new Error(say('It is not in this export.'));
  return found;
}

/** What a cited call ran; `undefined` while it is read. */
export function useCall(page: View, conversation: string, ref: string): CallRecord | Error | undefined {
  const [found, setFound] = useState<CallRecord | Error>();
  useEffect(() => {
    let over = false;
    readCall(page, conversation, ref).then(
      (call) => over || setFound(call),
      (error: Error) => over || setFound(error),
    );
    return () => {
      over = true;
    };
  }, [conversation, page, ref]);
  return found;
}
