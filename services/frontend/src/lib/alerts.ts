// Alerts as people read them: the kind's name, the reason in Hebrew, and where to go next.
// Pure, so it is tested without a server and shared by the home page and the alerts page.
import { INCIDENT_TYPES, LEVELS } from "./labels.ts";

export const ALERT_KIND: Record<string, string> = { red_flag: "דגל אדום", escalation: "הסלמה להנהלה", rule: "כלל אישי" };

const EDITED = " (incident edited)";
const RED_FLAG = "Red flag: ";
const typeName = (code: string) => INCIDENT_TYPES[code] ?? code;

/** The reason of an alert in Hebrew. The server writes a few fixed patterns; anything else is shown as is. */
export function alertReason(reason: string): string {
  let r = reason;
  let tail = "";
  if (r.endsWith(EDITED)) { r = r.slice(0, -EDITED.length); tail = " (התיעוד נערך מאז)"; }
  let m: RegExpMatchArray | null;
  if (r.startsWith(RED_FLAG)) {
    const terms = r.slice(RED_FLAG.length).split(",").map((t) => t.trim()).filter(Boolean);
    const words = terms.filter((t) => !t.startsWith("type:"));
    const types = terms.filter((t) => t.startsWith("type:")).map((t) => `סוג האירוע: ${typeName(t.slice(5))}`);
    const parts: string[] = [];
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

/** The link to the student's file, only when the alert really names a student. Red flags never do: they are
 *  raised on the record itself, which can involve several students. */
export function alertStudentHref(alert: { student_id: number | null | undefined }): string | null {
  const id = alert.student_id;
  return typeof id === "number" && Number.isInteger(id) && id > 0 ? `/students/${id}` : null;
}

/** One link per student the alert is about, to open their files from the alert. Red flags are raised on the
 *  record, so they link to everyone in it; older servers that send no list fall back to the alert's student. */
export function alertStudentLinks(alert: {
  student_id: number | null | undefined; students?: { id: number; name: string; class_name: string }[];
}): { href: string; label: string }[] {
  if (alert.students?.length) {
    return alert.students.map((s) => ({ href: `/students/${s.id}`, label: `לתיק של ${s.name} (${s.class_name})` }));
  }
  const href = alertStudentHref(alert);
  return href ? [{ href, label: "לתיק התלמיד" }] : [];
}

/** One line per alert kind, for the explanation at the top of the alerts page. */
export const ALERT_KIND_HELP: Record<string, string> = {
  red_flag: "בתיעוד הופיע ביטוי מסוכן, או שסוג האירוע הוא \"חשש לפגיעה עצמית\". נשלח מיד, בלי לחכות להערכה.",
  escalation: "הערכת הסיכון המליצה להעלות את המקרה להנהלה.",
  rule: "התקיים תנאי שהגדרתם בכללי ההתראה שלכם.",
};

/** The kinds this user can receive, in the page's order: members of the alerts area get all three; outside it,
 *  "alerts.red_flag" gets red flags only (shown in the review queue). */
export function alertKindsFor(perms: string[]): string[] {
  if (perms.includes("alerts.member")) return ["red_flag", "escalation", "rule"];
  return perms.includes("alerts.red_flag") ? ["red_flag"] : [];
}

/** Red flags, and escalations raised at level 4, come first and show red. */
export const isUrgent = (a: { kind: string; level?: number | null }) =>
  a.kind === "red_flag" || (a.kind === "escalation" && a.level === 4);

/** The open red flags a staff member outside the alerts area sees at the top of the review queue (members see
 *  them on the alerts page instead). */
export function redFlagsInQueue<T extends { kind: string; status: string }>(perms: string[], alerts: T[]): T[] {
  if (perms.includes("alerts.member")) return [];
  return alerts.filter((a) => a.kind === "red_flag" && a.status === "open");
}

/** The badge style of an alert kind. */
export const alertBadgeClass = (kind: string) => (kind === "red_flag" ? "badge flag" : kind === "escalation" ? "badge warn" : "badge");
