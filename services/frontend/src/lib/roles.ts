// The role of each student on an incident, as the staff mark it. Shared by the form and the student file.
export const ROLES = ["initiator", "target", "witness", "involved"] as const;
export type Role = (typeof ROLES)[number];

export const ROLE_LABELS: Record<Role, string> = {
  initiator: "פוגע/ת", target: "נפגע/ת", witness: "עד/ה", involved: "מעורב/ת",
};

const isRole = (r: unknown): r is Role => typeof r === "string" && (ROLES as readonly string[]).includes(r);

export function roleLabel(r: string | null | undefined): string {
  return isRole(r) ? ROLE_LABELS[r] : "לא סומן תפקיד";
}

/** The agent's suggestion fills only the roles the user has not chosen. */
export function mergeSuggestion(current: Record<number, string>, touched: Set<number>,
  suggested: Record<string, string>): Record<number, string> {
  const out = { ...current };
  for (const [id, role] of Object.entries(suggested)) {
    if (isRole(role) && !touched.has(Number(id))) out[Number(id)] = role;
  }
  return out;
}

/** The line by the save button after the system filled roles (higher up, in the students part, where someone
 *  typing the description does not see it): which roles it chose, e.g. "המערכת הציעה תפקידים לפי התיאור:
 *  אורין דיין: פוגע/ת; ביניאם: נפגע/ת. בדקו ושנו לפי הצורך." */
export function suggestionText(students: { name: string; role: string | null | undefined }[]): string {
  const list = students.map((s) => `${s.name}: ${roleLabel(s.role)}`).join("; ");
  return list
    ? `המערכת הציעה תפקידים לפי התיאור: ${list}. בדקו ושנו לפי הצורך.`
    : "המערכת הציעה תפקידים לפי התיאור. בדקו ושנו לפי הצורך.";
}

export function rolesFromForm(form: FormData, ids: number[]): Record<number, string> {
  const out: Record<number, string> = {};
  for (const id of ids) {
    const r = String(form.get(`role_${id}`) ?? "");
    if (isRole(r)) out[id] = r;
  }
  return out;
}

export function roleErrorText(code: string): string | undefined {
  if (code === "ROLE_MISSING") return "יש לבחור תפקיד לכל תלמיד";
  if (code === "ROLE_STUDENT_NOT_LISTED") return "נבחר תפקיד לתלמיד שלא נבחר באירוע. בדקו את רשימת התלמידים.";
  return undefined;
}
