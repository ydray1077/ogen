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

export const ALERT_KIND: Record<string, string> = { red_flag: "דגל אדום", escalation: "הסלמה להנהלה", rule: "כלל אישי" };

const EDITED = " (incident edited)";
const typeName = (code: string) => INCIDENT_TYPES[code] ?? code;

/** The reason of an alert in Hebrew. The server writes a few fixed patterns; anything else is shown as is. */
export function alertReason(reason: string): string {
  let r = reason;
  let tail = "";
  if (r.endsWith(EDITED)) { r = r.slice(0, -EDITED.length); tail = " (התיעוד נערך מאז)"; }
  let m: RegExpMatchArray | null;
  if (r.startsWith("Red flag: ")) {
    const terms = r.slice("Red flag: ".length).split(", ").map((t) => t.trim()).filter(Boolean);
    const words = terms.filter((t) => !t.startsWith("type:"));
    const types = terms.filter((t) => t.startsWith("type:")).map((t) => `סוג האירוע: ${typeName(t.slice(5))}`);
    const parts = [];
    if (words.length === 1) parts.push(`בתיעוד הופיע הביטוי ״${words[0]}״`);
    if (words.length > 1) parts.push(`בתיעוד הופיעו הביטויים ${words.map((w) => `״${w}״`).join(", ")}`);
    r = [...parts, ...types].join(" · ");
  } else if (r.startsWith("AI · ממתין לבדיקה: ")) {
    const rest = r.slice("AI · ממתין לבדיקה: ".length);
    r = rest.startsWith("הוסלם ע״י ") ? `הוסלם בבדיקה ע״י ${rest.slice("הוסלם ע״י ".length)}` : `המערכת המליצה להסלים: ${rest}`;
  } else if ((m = r.match(/^כלל: אירוע מסוג (\S+)$/))) {
    r = `תועד אירוע מסוג ${typeName(m[1])}`;
  } else if ((m = r.match(/^כלל: (\d+) אירועים מסוג (\S+) ב-(\d+) ימים$/))) {
    r = `התלמיד הגיע ל־${m[1]} אירועים מסוג ${typeName(m[2])} בתוך ${m[3]} ימים`;
  } else if ((m = r.match(/^כלל: רמת סיכון (\d) ומעלה מ-(\d)$/))) {
    r = `רמת הסיכון עלתה ל"${LEVELS[Number(m[1])] ?? m[1]}" (הכלל: מרמה ${m[2]} ומעלה)`;
  }
  return r + tail;
}

export const DIMENSIONS: Record<string, string> = {
  frequency: "תדירות", trend: "מגמה", severity: "חומרה", role: "תפקיד באירועים",
  red_flag_signs: "סימני סכנה", protective_factors: "גורמים מגנים",
};

export const ASSESSMENT_STATUS: Record<string, string> = {
  pending: "ההערכה בתהליך", pending_review: "ממתינה לבדיקת איש מקצוע", confirmed: "אושרה", changed: "שונתה בבדיקה",
  failed: "ההערכה נכשלה",
};

export const GENDERS: Record<string, string> = { male: "ז", female: "נ", other: "אחר" };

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
