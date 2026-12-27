// Ordering and choices for the home page. Pure, so they are tested without a server.
import { isUrgent } from "./alerts.ts";
import type { Alert, QueueItem, Student } from "./records.ts";

const time = (iso: string | null | undefined) => (iso ? new Date(iso).getTime() : -Infinity);

/** Students at level 3 and 4: level 4 first, then the newest to reach their level. */
export function attentionStudents(students: Student[]): Student[] {
  return students
    .filter((s) => (s.level ?? 0) >= 3)
    .sort((a, b) => (b.level ?? 0) - (a.level ?? 0) || time(b.level_since) - time(a.level_since) || a.name.localeCompare(b.name, "he"));
}

/** Assessments that wait for a decision. Failed ones (the system could not finish) are not counted as waiting:
 *  there is nothing to review in them until they are run again. */
export const waitingOnly = (items: QueueItem[]) => items.filter((a) => a.status !== "failed");

/** Review queue order: escalations first, then the system's level high to low, then oldest first. Failed ones last. */
export function sortQueue(items: QueueItem[]): QueueItem[] {
  return [...items].sort((a, b) =>
    Number(a.status === "failed") - Number(b.status === "failed")
    || Number(Boolean(b.escalate)) - Number(Boolean(a.escalate))
    || (b.level ?? 0) - (a.level ?? 0)
    || time(a.created_at) - time(b.created_at));
}

/** Urgent first (red flags and level 4 escalations), then the rest; newest first in each. */
export function sortAlerts(alerts: Alert[]): Alert[] {
  return [...alerts].sort((a, b) => Number(isUrgent(b)) - Number(isUrgent(a)) || time(b.created_at) - time(a.created_at));
}

/** The title of a home panel. The count is shown large before the text, but only from two up: "one" and "none" are
 *  said in words, as Hebrew needs. */
export function panelTitle(n: number, none: string, one: string, many: string): { count: number | null; text: string } {
  if (n === 0) return { count: null, text: none };
  return n === 1 ? { count: null, text: one } : { count: n, text: many };
}

/** An assessment's own card in the review queue. */
export const reviewHref = (assessmentId: number) => `/review#assessment-${assessmentId}`;

/** Who sees the note "why you have no review queue": people who receive red flags (and so expect to act on
 *  them) but cannot review assessments. */
export const showsReviewNote = (perms: string[]) => !perms.includes("assessment.review") && perms.includes("alerts.red_flag");
