// The review queue page. Pure, so it is tested without a server.
import { LEVELS } from "./labels.ts";
import { sortQueue, waitingOnly } from "./home.ts";
import type { QueueItem } from "./records.ts";

export { sortQueue, waitingOnly };

/** Waiting cards shown at first, and how many more each press of the button adds. */
export const PAGE = 10;

/** The queue to show: the server's items, plus the ones this page has just sent a decision for. Those are gone from
 *  the server's queue after saving, but their card stays (with the success message) until the next page load, in
 *  the very place it was: right after the card that was above it when the decision was sent (`order`, the ids as
 *  shown then), or first when none of those is left. Nothing already on the screen moves; the server's items are in
 *  queue order (escalations, then the system's level high to low, then oldest; failed ones last). */
export function withKept(items: QueueItem[], kept: QueueItem[], order: number[] = []): QueueItem[] {
  const ids = new Set(items.map((i) => i.id));
  const out = sortQueue(items);
  const at = (id: number) => { const i = order.indexOf(id); return i < 0 ? Infinity : i; };
  // Placed top to bottom, so a kept card can follow another kept card.
  const extra = kept.filter((k) => !ids.has(k.id)).sort((a, b) => at(a.id) - at(b.id));
  for (const k of extra) {
    const i = order.indexOf(k.id);
    if (i < 0) { out.push(k); continue; }
    let pos = 0;
    for (let j = i - 1; j >= 0; j--) {
      const p = out.findIndex((x) => x.id === order[j]);
      if (p >= 0) { pos = p + 1; break; }
    }
    out.splice(pos, 0, k);
  }
  return out;
}

/** What replaces a card's decision box after sending it: the saved decision, or the "already reviewed" (409)
 *  message. Null for other errors, which stay in the decision box so the user can try again. `sent` is what the
 *  form sent, `suggested` the system's suggestion (the fallback when the server does not say what it saved). */
export type Outcome =
  | { ok: true; changed: boolean; level: number; newEscalation: boolean }
  | { ok: false; message: string };
export function reviewOutcome(
  state: { done?: boolean; status?: string; level?: number; escalate?: boolean; error?: string; conflict?: boolean },
  sent: { level: number; escalate: boolean }, suggested: { level: number; escalate: boolean },
): Outcome | null {
  if (state.done) {
    const changed = state.status ? state.status === "changed"
      : sent.level !== suggested.level || sent.escalate !== suggested.escalate;
    return { ok: true, changed, level: state.level ?? sent.level, newEscalation: (state.escalate ?? sent.escalate) && !suggested.escalate };
  }
  if (state.conflict && state.error) return { ok: false, message: state.error };
  return null;
}

/** The queue split into the cards that wait for a decision and the failed ones (listed apart, at the bottom). */
export function splitQueue(items: QueueItem[]): { waiting: QueueItem[]; failed: QueueItem[] } {
  return { waiting: waitingOnly(items), failed: items.filter((a) => a.status === "failed") };
}

const newer = (a: QueueItem, b: QueueItem) =>
  new Date(a.created_at).getTime() - new Date(b.created_at).getTime() || a.id - b.id;

/** When a student has more than one waiting assessment: how many, and what reviewing does to the others.
 *  As in the records service, a review replaces the student's older open assessments, never newer ones. */
export function siblingNote(waiting: QueueItem[], a: QueueItem): string | null {
  const same = waiting.filter((x) => x.student_id === a.student_id);
  if (same.length < 2) return null;
  const newest = same.reduce((m, x) => (newer(x, m) > 0 ? x : m));
  return newest.id === a.id
    ? `לתלמיד יש ${same.length} הערכות ממתינות, וזו החדשה מביניהן. בדיקה שלה תחליף גם את הקודמות.`
    : `לתלמיד יש ${same.length} הערכות ממתינות, וזו לא החדשה מביניהן. בדיקה של החדשה תחליף גם את זו.`;
}

/** The level now in a student's file, for the "הרמה הנוכחית בתיק" line: the level this page has just saved for the
 *  student (a review sets the file's level to its final level), else the one loaded with the page. Undefined (the
 *  line is not shown) when the page could not load the levels (as before any save), or when the student is not
 *  among them: the page loads only the levels of students in the queue, so after a refresh a card kept on the
 *  screen may have none. */
export function fileLevel(
  loaded: Record<number, number | null> | null, saved: Record<number, number>, studentId: number,
): number | null | undefined {
  if (!loaded) return undefined;
  if (studentId in saved) return saved[studentId];
  return studentId in loaded ? loaded[studentId] : undefined;
}

/** The warning in the decision box when saving would lower the level in the file. In the records service a review
 *  always sets the student's level to the chosen final level, also when it is lower than the current one. */
export function lowerWarning(current: number | null | undefined, chosen: number, changed: boolean): string | null {
  if (current === null || current === undefined || chosen >= current) return null;
  const from = LEVELS[current], to = LEVELS[chosen];
  return changed
    ? `השמירה תוריד את הרמה בתיק מ"${from}" ל"${to}".`
    : `אישור ההצעה יוריד את הרמה בתיק מ"${from}" ל"${to}".`;
}

/** The "show more" button and the line next to it, for `remaining` waiting cards not shown yet. */
export function moreText(remaining: number): { button: string; rest: string } {
  const next = Math.min(PAGE, remaining);
  return {
    button: next === 1 ? "הצגת הערכה נוספת אחת" : `הצגת ${next} הערכות נוספות`,
    rest: remaining === 1 ? "נותרה עוד הערכה ממתינה אחת." : `נותרו עוד ${remaining} הערכות ממתינות.`,
  };
}

/** For the home card: "לא הושלמו {N} הערכות" (a visible line never starts with a number). */
export const failedText = (n: number) => (n === 1 ? "הערכה אחת לא הושלמה" : `לא הושלמו ${n} הערכות`);
