import { test } from "node:test";
import assert from "node:assert/strict";
import { alertReason, countText, errorText } from "./labels.ts";

test("the general 422 text says nothing about step dates", () => {
  assert.doesNotMatch(errorText(422), /תאריך/);
});

test("alert reasons are shown in Hebrew", () => {
  assert.equal(alertReason("Red flag: למות"), "בתיעוד הופיע הביטוי ״למות״");
  assert.equal(alertReason("Red flag: type:self_harm_concern"), "סוג האירוע: חשש לפגיעה עצמית");
  assert.equal(alertReason("Red flag: למות, type:self_harm_concern (incident edited)"),
    "בתיעוד הופיע הביטוי ״למות״ · סוג האירוע: חשש לפגיעה עצמית (התיעוד נערך מאז)");
  assert.equal(alertReason("Red flag: למות, להתאבד"), "בתיעוד הופיעו הביטויים ״למות״, ״להתאבד״");
  assert.equal(alertReason("AI · ממתין לבדיקה: חומרה גבוהה"), "המערכת המליצה להסלים: חומרה גבוהה");
  assert.equal(alertReason("AI · ממתין לבדיקה: הוסלם ע״י רונית לוי: שיחה"), "הוסלם בבדיקה ע״י רונית לוי: שיחה");
  assert.equal(alertReason("כלל: אירוע מסוג violence"), "תועד אירוע מסוג אלימות");
  assert.equal(alertReason("כלל: 3 אירועים מסוג threat ב-30 ימים"), "התלמיד הגיע ל־3 אירועים מסוג איום בתוך 30 ימים");
  assert.equal(alertReason("כלל: רמת סיכון 4 ומעלה מ-3"), "רמת הסיכון עלתה ל\"חייב התערבות\" (הכלל: מרמה 3 ומעלה)");
  assert.equal(alertReason("משהו אחר"), "משהו אחר");
});

test("counts: one in words, otherwise the number", () => {
  assert.equal(countText(1, "הערכה אחת", "הערכות"), "הערכה אחת");
  assert.equal(countText(4, "הערכה אחת", "הערכות"), "4 הערכות");
});
