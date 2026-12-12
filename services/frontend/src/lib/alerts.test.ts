import { test } from "node:test";
import assert from "node:assert/strict";
import { ALERT_KIND, ALERT_KIND_HELP, alertKindsFor, alertReason, alertStudentHref, alertStudentLinks, isUrgent, redFlagsInQueue } from "./alerts.ts";

test("red flag reasons: one phrase, several phrases, an incident type, both, the edited suffix", () => {
  assert.equal(alertReason("Red flag: למות"), "בתיעוד הופיע הביטוי ״למות״");
  assert.equal(alertReason("Red flag: למות, להתאבד"), "בתיעוד הופיעו הביטויים ״למות״, ״להתאבד״");
  assert.equal(alertReason("Red flag: type:self_harm_concern"), "סוג האירוע: חשש לפגיעה עצמית");
  assert.equal(alertReason("Red flag: type:violence"), "סוג האירוע: אלימות");
  assert.equal(alertReason("Red flag: למות, type:self_harm_concern"), "בתיעוד הופיע הביטוי ״למות״ · סוג האירוע: חשש לפגיעה עצמית");
  assert.equal(alertReason("Red flag: למות, type:self_harm_concern (incident edited)"),
    "בתיעוד הופיע הביטוי ״למות״ · סוג האירוע: חשש לפגיעה עצמית (התיעוד נערך מאז)");
  assert.equal(alertReason("Red flag: נוגע בי (incident edited)"), "בתיעוד הופיע הביטוי ״נוגע בי״ (התיעוד נערך מאז)");
});

test("escalation and rule reasons are in Hebrew, with type codes translated", () => {
  assert.equal(alertReason("AI · ממתין לבדיקה: חומרה גבוהה"), "המערכת המליצה להסלים: חומרה גבוהה");
  assert.equal(alertReason("AI · ממתין לבדיקה: הוסלם ע״י רונית לוי: שיחה"), "הוסלם בבדיקה ע״י רונית לוי: שיחה");
  assert.equal(alertReason("כלל: אירוע מסוג violence"), "תועד אירוע מסוג אלימות");
  assert.equal(alertReason("כלל: 3 אירועים מסוג threat ב-30 ימים"), "התלמיד הגיע ל־3 אירועים מסוג איום בתוך 30 ימים");
  assert.equal(alertReason("כלל: רמת סיכון 4 ומעלה מ-3"), "רמת הסיכון עלתה ל\"חייב התערבות\" (הכלל: מרמה 3 ומעלה)");
  assert.equal(alertReason("כלל: אירוע מסוג verbal_abuse (incident edited)"), "תועד אירוע מסוג אלימות מילולית (התיעוד נערך מאז)");
  assert.equal(alertReason("משהו אחר"), "משהו אחר");
});

test("no Latin left in a translated red flag", () => {
  assert.doesNotMatch(alertReason("Red flag: למות, type:self_harm_concern (incident edited)"), /[A-Za-z]/);
});

test("student link only when the alert carries a student id", () => {
  assert.equal(alertStudentHref({ student_id: 12 }), "/students/12");
  assert.equal(alertStudentHref({ student_id: null }), null);
  assert.equal(alertStudentHref({ student_id: undefined }), null);
  assert.equal(alertStudentHref({ student_id: 0 }), null);
});

test("the kinds explained are the ones the user can receive", () => {
  assert.deepEqual(alertKindsFor(["alerts.red_flag"]), ["red_flag"]);
  assert.deepEqual(alertKindsFor(["alerts.member", "alerts.red_flag"]), ["red_flag", "escalation", "rule"]);
  for (const k of ["red_flag", "escalation", "rule"]) assert.ok(ALERT_KIND[k] && ALERT_KIND_HELP[k]);
});

test("student links: every student of the record, else the alert's student, else none", () => {
  const two = [{ id: 4, name: "דנה לוי", class_name: "ח1" }, { id: 9, name: "רון כץ", class_name: "ח1" }];
  assert.deepEqual(alertStudentLinks({ student_id: null, students: two }), [
    { href: "/students/4", label: "לתיק של דנה לוי (ח1)" }, { href: "/students/9", label: "לתיק של רון כץ (ח1)" }]);
  assert.deepEqual(alertStudentLinks({ student_id: 12 }), [{ href: "/students/12", label: "לתיק התלמיד" }]);
  assert.deepEqual(alertStudentLinks({ student_id: null, students: [] }), []);
});

test("urgent: red flags and level 4 escalations only", () => {
  assert.equal(isUrgent({ kind: "red_flag" }), true);
  assert.equal(isUrgent({ kind: "escalation", level: 4 }), true);
  assert.equal(isUrgent({ kind: "escalation", level: 3 }), false);
  assert.equal(isUrgent({ kind: "rule", level: 4 }), false);
});

test("red flags in the queue: only outside the alerts area, only open ones", () => {
  const al = [{ id: 1, kind: "red_flag", status: "open" }, { id: 2, kind: "escalation", status: "open" },
    { id: 3, kind: "red_flag", status: "closed" }];
  assert.deepEqual(redFlagsInQueue(["alerts.red_flag"], al).map((a) => a.id), [1]);
  assert.deepEqual(redFlagsInQueue(["alerts.red_flag", "alerts.member"], al), []);
});

test("kinds: members get all three, a red flag holder outside the area only red flags", () => {
  assert.deepEqual(alertKindsFor(["alerts.member"]), ["red_flag", "escalation", "rule"]);
  assert.deepEqual(alertKindsFor(["alerts.red_flag"]), ["red_flag"]);
  assert.deepEqual(alertKindsFor([]), []);
});
