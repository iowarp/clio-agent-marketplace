/** One way to show an object, and what the page keeps of how the reader left the file. */

/** How the viewer shows the current object. CLIO's frame has the buttons for them. */
export const MODES = ['table', 'plot', 'image', 'attributes'] as const;
export type Mode = (typeof MODES)[number];

/**
 * One dimension in h5web's dimension mapper: the slice index shown, the axis
 * it is drawn along, or `null` where h5web locks it.
 */
export type DimSlot = number | 'x' | 'y' | null;

/** A reader's view of one object. A page that loads again returns to it. */
export type ViewMemory = {
  locator: string;
  mode?: Mode;
  explorer: boolean;
  /** Whether the pane fit the tree beside the data when this was read. */
  wide: boolean;
  mapping?: DimSlot[];
};
