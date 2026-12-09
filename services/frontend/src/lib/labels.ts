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

export const levelLabel = (l: number | null) => (l === null ? "לא הוערך" : LEVELS[l]);

export function errorText(status: number): string {
  if (status === 403) return "אין לך הרשאה לפעולה הזו";
  return "משהו השתבש, נסו שוב";
}

export const fmtDate = (iso: string) =>
  new Date(iso).toLocaleString("he-IL", { dateStyle: "short", timeStyle: "short", timeZone: "Asia/Jerusalem" });

export const DIMENSIONS: Record<string, string> = {
  frequency: "תדירות", trend: "מגמה", severity: "חומרה", role: "תפקיד באירועים",
  red_flag_signs: "סימני סכנה", protective_factors: "גורמים מגנים",
};

export const EMOTIONS: Record<string, string> = {
  anger: "כעס", fear: "פחד / חרדה", sadness: "עצב / הסתגרות", shame: "בושה", unclear: "לא ברור",
};

export const ASSESSMENT_STATUS: Record<string, string> = {
  pending: "ההערכה בתהליך", pending_review: "ממתינה לבדיקת איש מקצוע", confirmed: "אושרה", changed: "שונתה בבדיקה",
  failed: "ההערכה נכשלה",
};

export const GENDERS: Record<string, string> = { male: "ז", female: "נ", other: "אחר" };

export const PERMISSIONS: Record<string, string> = {
  "incident.create": "תיעוד אירוע חריג", "session.create": "תיעוד שיחה", "incident.edit": "עריכת רשומות של אחרים",
  "student.view": "צפייה בתיקים", "emotion.set": "קביעת מחוג רגשי", "assessment.review": "בדיקת הערכות",
  "plan.create": "בניית תוכנית פעולה", "alerts.receive": "קבלת התראות וכללים", "alerts.red_flag": "קבלת דגלים אדומים",
  "roles.manage": "ניהול תפקידים",
};

export type Rule = { id: number; kind: "type" | "count" | "level"; params: Record<string, string | number> };

export function describeRule(r: Rule): string {
  const t = INCIDENT_TYPES[String(r.params.type)] ?? r.params.type;
  if (r.kind === "type") return `כל אירוע מסוג ${t}`;
  if (r.kind === "count") return `${r.params.n} אירועים או יותר מסוג ${t} ב-${r.params.days ?? 30} ימים`;
  return `רמת סיכון ${r.params.min_level} (${LEVELS[Number(r.params.min_level)]}) ומעלה`;
}
