export const INCIDENT_TYPES: Record<string, string> = {
  violence: "אלימות",
  harassment: "הטרדה",
  threat: "איום",
  verbal_abuse: "אלימות מילולית",
  self_harm_concern: "חשש לפגיעה עצמית",
  other: "אחר",
};

export const LEVELS: Record<number, string> = {
  1: "לא בסכנה",
  2: "קיים סיכון פוטנציאלי",
  3: "בסיכון",
  4: "חייב התערבות",
};

export const levelLabel = (l: number | null) => (l === null ? "טרם הוערך" : LEVELS[l]);

/** A level in a select list: "בסיכון (רמה 3)". */
export const levelOption = (l: number) => `${LEVELS[l]} (רמה ${l})`;

export const FORBIDDEN_TEXT = "אין לך הרשאה לפעולה הזו. מנהל המערכת מגדיר הרשאות בדף \"תפקידים והרשאות\".";

export function errorText(status: number): string {
  if (status === 403) return FORBIDDEN_TEXT;
  return "הפעולה לא הושלמה בגלל תקלה. נסו שוב בעוד רגע.";
}

export const fmtDate = (iso: string) =>
  new Date(iso).toLocaleString("he-IL", { dateStyle: "short", timeStyle: "short", timeZone: "Asia/Jerusalem" });

/** Date only, as in "מאז 12.12.2026". */
export const fmtDay = (iso: string) =>
  new Date(iso).toLocaleDateString("he-IL", { dateStyle: "short", timeZone: "Asia/Jerusalem" });

/** "הערכה אחת" for one, "{n} הערכות" otherwise (zero is the caller's business). */
export const countText = (n: number, one: string, many: string) => (n === 1 ? one : `${n} ${many}`);

/** A reason the system wrote, with its one count in the wrong number fixed: "1 אירועים חריגים" → "אירוע חריג אחד". */
export const whyText = (text: string) =>
  text.replace(/(^|[^\d])1 אירועים חריגים/g, "$1אירוע חריג אחד").replace(/(^|[^\d])1 אירועים/g, "$1אירוע אחד");

export const DIMENSIONS: Record<string, string> = {
  frequency: "תדירות", trend: "מגמה", severity: "חומרה", role: "תפקיד באירועים",
  red_flag_signs: "סימני סכנה", protective_factors: "גורמים מגנים",
};

export const ASSESSMENT_STATUS: Record<string, string> = {
  pending: "המערכת מעריכה (עד שתי דקות)", pending_review: "ממתינה לבדיקה", confirmed: "אושרה בבדיקה", changed: "שונתה בבדיקה",
  failed: "ההערכה לא הושלמה", superseded: "הוחלפה בהערכה חדשה",
};

export const GENDERS: Record<string, string> = { male: "בן", female: "בת", other: "אחר" };

export const PERMISSIONS: Record<string, string> = {
  "incident.create": "תיעוד אירוע חריג", "session.create": "תיעוד שיחה", "incident.edit": "עריכת רשומות של אחרים",
  "student.view": "צפייה בתיקים", "steps.record": "תיעוד צעדי טיפול", "assessment.review": "בדיקת הערכות",
  "plan.create": "בניית תוכנית פעולה", "alerts.receive": "קבלת התראות וכללים", "alerts.red_flag": "קבלת דגלים אדומים",
  "roles.manage": "ניהול תפקידים",
  "school.manage": "ניהול תקנון בית הספר",
};

export type Rule = { id: number; kind: "type" | "count" | "level"; params: Record<string, string | number> };

export function describeRule(r: Rule): string {
  const t = INCIDENT_TYPES[String(r.params.type)] ?? r.params.type;
  if (r.kind === "type") return `כל אירוע מסוג ${t}`;
  if (r.kind === "count") return `${r.params.n} אירועים או יותר מסוג ${t} ב-${r.params.days ?? 30} ימים`;
  return `רמת סיכון ${r.params.min_level} (${LEVELS[Number(r.params.min_level)]}) ומעלה`;
}
