import { useEffect, useRef, type ReactNode } from 'react';
import { Button, CloseIcon } from './@clio/view-kit-react.js';
import { say } from './words';

/** Below this width of the view the panels are a sheet along its bottom. The style sheet has it too. */
const SHEET_BELOW_PX = 672;

/** One tool's panel: a named card that can be closed. */
export function ToolPanel({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  return (
    <section aria-label={title} className="panel">
      <div className="panel-title">
        <h3>{title}</h3>
        <Button
          aria-label={say('Close {title}', { title })}
          className="small-icon"
          onClick={onClose}
          size="icon"
          variant="ghost"
        >
          <CloseIcon aria-hidden="true" />
        </Button>
      </div>
      {children}
    </section>
  );
}

/**
 * The open tools' panels: a column at the right, or on a phone a sheet along the bottom that
 * scrolls. The sheet says how much of the view it covers, so the model stays above it.
 */
export function ToolColumn({
  children,
  onCover,
}: {
  children: ReactNode;
  onCover: (pixels: number) => void;
}) {
  const column = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const element = column.current;
    const view = element?.parentElement;
    if (!element || !view) return;
    const report = () =>
      onCover(view.clientWidth < SHEET_BELOW_PX ? Math.round(element.offsetHeight + 8) : 0);
    const observer = new ResizeObserver(report);
    observer.observe(element);
    observer.observe(view);
    return () => {
      observer.disconnect();
      onCover(0);
    };
  }, [onCover]);
  return (
    <div ref={column} className="tools">
      {children}
    </div>
  );
}
