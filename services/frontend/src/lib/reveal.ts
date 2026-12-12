// Browser only: bring a message the user must see into view (and, with reveal, give it the focus).

/** Focus `el` (it needs tabIndex={-1}) and scroll it just into view: no jump when it is already visible, and no
 *  smooth animation for users who asked the system for reduced motion. */
export function reveal(el: HTMLElement | null): void {
  if (!el) return;
  el.focus({ preventScroll: true });
  scrollNear(el);
}

/** Scroll `el` just into view, as reveal does, but leave the focus where it is. */
export function scrollNear(el: HTMLElement | null): void {
  if (!el) return;
  const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
  el.scrollIntoView({ block: "nearest", behavior: reduce ? "auto" : "smooth" });
}
