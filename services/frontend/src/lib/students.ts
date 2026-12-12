// The students list: classes found in the data, the default order, the filters and the count line.
// Pure, so it is tested without a server. Filtering happens on the page: the list is loaded once, in full.
import { countText } from "./labels.ts";

type Row = { name: string; class_name: string; level: number | null };

/** Levels 3 and 4 ("בסיכון" and "חייב התערבות"). */
export const needsAttention = (s: { level: number | null }) => (s.level ?? 0) >= 3;

const byClass = (a: string, b: string) => a.localeCompare(b, "he", { numeric: true });

/** Every class that appears in the data, in school order (ז1, ז2, ח1 … ט2, י1). */
export function classList(students: { class_name: string }[]): string[] {
  return [...new Set(students.map((s) => s.class_name).filter(Boolean))].sort(byClass);
}

/** Default order: risk level high to low, "טרם הוערך" last, then class, then name. */
export function sortStudents<T extends Row>(students: T[]): T[] {
  return [...students].sort((a, b) =>
    (b.level ?? 0) - (a.level ?? 0) || byClass(a.class_name, b.class_name) || a.name.localeCompare(b.name, "he"));
}

export type StudentFilter = { className?: string | null; attention?: boolean; query?: string };

const norm = (s: string) => s.replace(/\s+/g, " ").trim().toLocaleLowerCase("he");

/** The students that match every active filter: class, "needs attention", and a part of the name. */
export function filterStudents<T extends Row>(students: T[], f: StudentFilter): T[] {
  const q = norm(f.query ?? "");
  return students.filter((s) =>
    (!f.className || s.class_name === f.className)
    && (!f.attention || needsAttention(s))
    && (!q || norm(s.name).includes(q)));
}

/** The line next to the title: "152 תלמידים", or "מוצגים 6 מתוך 152" while filtering. */
export function shownText(shown: number, total: number): string {
  if (shown === total) return total === 0 ? "אין תלמידים" : countText(total, "תלמיד אחד", "תלמידים");
  if (shown === 0) return `אין תוצאות מתוך ${total}`;
  if (shown === 1) return `מוצג תלמיד אחד מתוך ${total}`;
  return `מוצגים ${shown} מתוך ${total}`;
}

/** The list's address for a set of chips (the search box is not part of it). */
export function studentsHref(className: string | null | undefined, attention: boolean): string {
  const qs = new URLSearchParams();
  if (className) qs.set("class_name", className);
  if (attention) qs.set("attention", "1");
  const s = qs.toString();
  return s ? `/students?${s}` : "/students";
}
