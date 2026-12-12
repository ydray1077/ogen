// The new-record form's own checks. They mirror what the records service already requires (and nothing more),
// so the user sees in Hebrew, before saving, what the server would refuse. Pure, so they are tested without a server.

export type RecordKind = "incident" | "session";

export type RecordDraft = {
  kind: RecordKind;
  date: string;
  time: string;
  students: { id: number; name: string }[];
  roles: Record<number, string>;
  types: string[];
  description: string;
};

export type Missing = "when" | "students" | "roles" | "types" | "description";

/** The required parts not filled yet, in the order they appear in the form. */
export function missingParts(d: RecordDraft): Missing[] {
  const out: Missing[] = [];
  if (!d.date || !d.time) out.push("when");
  if (d.students.length === 0) out.push("students");
  if (d.kind === "incident" && d.students.some((s) => !d.roles[s.id])) out.push("roles");
  if (d.kind === "incident" && d.types.length === 0) out.push("types");
  if (!d.description.trim()) out.push("description");
  return out;
}

/** Students on an incident who still have no role. */
export const studentsWithoutRole = (d: RecordDraft) => (d.kind === "incident" ? d.students.filter((s) => !d.roles[s.id]) : []);

function partName(m: Missing, d: RecordDraft): string {
  if (m === "when") return "תאריך ושעה";
  if (m === "students") return "תלמיד אחד לפחות";
  if (m === "types") return "סוג האירוע";
  if (m === "description") return d.kind === "session" ? "סיכום השיחה" : "תיאור האירוע";
  const without = studentsWithoutRole(d);
  return without.length === 1 ? `תפקיד באירוע ל${without[0].name}` : `תפקיד באירוע ל־${without.length} תלמידים`;
}

/** "א", "א וב", "א, ב וג" (the Hebrew "and" is a prefix of the last item). */
export function hebrewList(items: string[]): string {
  if (items.length <= 1) return items.join("");
  return `${items.slice(0, -1).join(", ")} ו${items[items.length - 1]}`;
}

/** The one line next to the save button: what is still missing, or null when the form can be saved. */
export function missingText(d: RecordDraft): string | null {
  const m = missingParts(d);
  if (m.length === 0) return null;
  return `חסר כדי לשמור: ${hebrewList(m.map((x) => partName(x, d)))}.`;
}
