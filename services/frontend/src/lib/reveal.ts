// Browser only: bring a message the user must see into view and give it the focus.

/** Focus `el` (it needs tabIndex={-1}) and scroll it just into view: no jump when it is already visible, and no
 *  smooth animation for users who asked the system for reduced motion. */
export function reveal(el: HTMLElement | null): void {
  if (!el) return;
  const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
  el.focus({ preventScroll: true });
  el.scrollIntoView({ block: "nearest", behavior: reduce ? "auto" : "smooth" });
}
