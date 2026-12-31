/**
 * Report the explorer's selected path whenever it changes.
 *
 * h5web's `App` exposes no selection callback, so this watches the tree items
 * it renders (`role="treeitem"` with `aria-selected` and `data-path`). It
 * reports nothing while the sidebar is closed, because the tree is unmounted.
 */
export function observeSelection(root: Element, onSelect: (locator: string) => void): () => void {
  let last: string | undefined;
  const check = () => {
    const selected = root.querySelector('[role="treeitem"][aria-selected="true"][data-path]');
    const locator = selected?.getAttribute('data-path') ?? undefined;
    if (locator !== undefined && locator !== last) {
      last = locator;
      onSelect(locator);
    }
  };
  const observer = new MutationObserver(check);
  observer.observe(root, {
    subtree: true,
    childList: true,
    attributes: true,
    attributeFilter: ['aria-selected'],
  });
  check();
  return () => observer.disconnect();
}
