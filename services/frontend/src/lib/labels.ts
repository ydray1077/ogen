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

/** Permission names, in the order of the roles page. */
export const PERMISSIONS: Record<string, string> = {
  "incident.create": "תיעוד אירוע חריג", "session.create": "תיעוד שיחה", "incident.edit": "עריכת תיעוד של אחרים",
  "steps.record": "תיעוד צעדים שננקטו", "student.view": "צפייה בתיקי תלמידים", "plan.create": "בניית תוכנית פעולה",
  "assessment.review": "בדיקת הערכות", "alerts.receive": "קבלת התראות והגדרת כללים", "alerts.red_flag": "קבלת דגלים אדומים",
  "roles.manage": "ניהול תפקידים והרשאות", "school.manage": "ניהול תקנון בית הספר",
};

/** One line under each permission on the roles page: what it lets a staff member do. */
export const PERMISSION_HELP: Record<string, string> = {
  "incident.create": "תיעוד אירועים חריגים, ועריכה של אירועים שתיעדתם בעצמכם.",
  "session.create": "תיעוד שיחות עם תלמידים. שיחה שמופיע בה ביטוי מסוכן נשמרת כאירוע חריג.",
  "incident.edit": "עריכת אירועים, שיחות וצעדים שננקטו שתיעדו אנשי צוות אחרים.",
  "steps.record": "הוספת צעד שננקט לאירוע או לשיחה בתיק התלמיד.",
  "student.view": "רשימת התלמידים, תיקים, תוכניות פעולה ותקנון בית הספר. כל פתיחת תיק נרשמת.",
  "plan.create": "בניית תוכנית פעולה ותוכנית מעודכנת בתיק התלמיד.",
  "assessment.review": "אישור או שינוי של רמת הסיכון שהמערכת הציעה, וסגירת דגלים אדומים. בלי בדיקה, רמת הסיכון בתיק לא מתעדכנת.",
  "alerts.receive": "קבלת התראות הסלמה, והגדרת כללי התראה אישיים.",
  "alerts.red_flag": "התראה מיידית כשמופיע בתיעוד ביטוי מסוכן או אירוע מסוג \"חשש לפגיעה עצמית\".",
  "roles.manage": "עריכת הדף הזה: תפקידים, הרשאות ושיוך אנשי צוות.",
  "school.manage": "העלאה, החלפה והסרה של תקנון בית הספר.",
};

/** The permissions in four groups, with their headings. */
export const PERMISSION_GROUPS: { title: string; keys: string[] }[] = [
  { title: "תיעוד", keys: ["incident.create", "session.create", "incident.edit", "steps.record"] },
  { title: "תלמידים, הערכות ותוכניות", keys: ["student.view", "plan.create", "assessment.review"] },
  { title: "התראות", keys: ["alerts.receive", "alerts.red_flag"] },
  { title: "ניהול", keys: ["roles.manage", "school.manage"] },
];

/** "אין אנשי צוות" / "איש צוות אחד" / "{n} אנשי צוות". */
export const staffCountText = (n: number) => (n === 0 ? "אין אנשי צוות" : countText(n, "איש צוות אחד", "אנשי צוות"));

/** Why someone without assessment.review sees no review button or queue, and whom to ask. */
export const noReviewRightsText = (role: string) =>
  `בדיקת הערכות הסיכון נעשית בידי אנשי צוות שקיבלו הרשאת 'בדיקת הערכות'. לתפקיד שלך (${role}) אין הרשאה זו. `
  + "כדי לדעת מי בודק, או כדי לקבל את ההרשאה, פנו למנהל/ת המערכת של בית הספר.";

export type Rule = { id: number; kind: "type" | "count" | "level"; params: Record<string, string | number> };

const ruleType = (p: Rule["params"]) => INCIDENT_TYPES[String(p.type)] ?? String(p.type);
const eventsText = (n: unknown) => (Number(n) === 1 ? "אירוע אחד" : `${n} אירועים`);
const daysText = (d: unknown) => (Number(d) === 1 ? "יום אחד" : `${d} ימים`);
const ruleDays = (p: Rule["params"]) => p.days ?? 30;

/** A saved rule in the list of active rules. */
export function describeRule(r: Pick<Rule, "kind" | "params">): string {
  const p = r.params;
  if (r.kind === "type") return `כל אירוע מסוג ${ruleType(p)}, לכל תלמיד`;
  if (r.kind === "count") {
    const n = Number(p.n) === 1 ? "לפחות אירוע אחד" : `לפחות ${p.n} אירועים`;
    return `${n} מסוג ${ruleType(p)} לאותו תלמיד, בתוך ${daysText(ruleDays(p))}`;
  }
  return `תלמיד שעולה לרמת סיכון "${LEVELS[Number(p.min_level)] ?? p.min_level}" ומעלה`;
}

/** The live line above "הוספת הכלל": what the rule being written will do. */
export function rulePreview(r: Pick<Rule, "kind" | "params">): string {
  const p = r.params;
  if (r.kind === "type") return `תקבלו התראה בכל פעם שמתועד אירוע מסוג ${ruleType(p)}, על כל תלמיד שמופיע בו.`;
  if (r.kind === "count") {
    return `תקבלו התראה כשלתלמיד אחד יהיו ${eventsText(p.n)} מסוג ${ruleType(p)} בתוך ${daysText(ruleDays(p))}.`;
  }
  return `תקבלו התראה כשרמת הסיכון של תלמיד תעלה ל"${LEVELS[Number(p.min_level)] ?? p.min_level}" ומעלה.`;
}

export const RULE_RANGE_ERROR = "הכלל לא נוסף: מספר האירועים צריך להיות בין 1 ל־50, ומספר הימים בין 1 ל־365.";

/** The server's limits for a count rule (whole numbers, 1-50 events in 1-365 days), checked before sending. */
export function ruleProblem(kind: string, n: string, days: string): string | null {
  if (kind !== "count") return null;
  const ok = (v: string, max: number) => /^\d+$/.test(v.trim()) && Number(v) >= 1 && Number(v) <= max;
  return ok(n, 50) && ok(days, 365) ? null : RULE_RANGE_ERROR;
}
