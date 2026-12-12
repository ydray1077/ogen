import { test } from "node:test";
import assert from "node:assert/strict";
import {
  countText, describeRule, errorText, levelLabel, levelOption, noReviewRightsText, PERMISSION_GROUPS, PERMISSION_HELP, PERMISSIONS,
  ruleProblem, rulePreview, RULE_RANGE_ERROR, staffCountText, whyText,
} from "./labels.ts";

test("the general 422 text says nothing about step dates", () => {
  assert.doesNotMatch(errorText(422), /תאריך/);
});

test("level labels: not assessed yet, and the select-list form", () => {
  assert.equal(levelLabel(null), "טרם הוערך");
  assert.equal(levelOption(3), "בסיכון (רמה 3)");
});

test("counts: one in words, otherwise the number", () => {
  assert.equal(countText(1, "הערכה אחת", "הערכות"), "הערכה אחת");
  assert.equal(countText(4, "הערכה אחת", "הערכות"), "4 הערכות");
});

test("the system's reasons say one record in the singular", () => {
  assert.equal(whyText("1 אירועים חריגים ב-30 הימים האחרונים"), "אירוע חריג אחד ב-30 הימים האחרונים");
  assert.equal(whyText("1 אירועים ב-30 הימים האחרונים, לעומת 3 ב-30 הימים שלפניהם"), "אירוע אחד ב-30 הימים האחרונים, לעומת 3 ב-30 הימים שלפניהם");
  assert.equal(whyText("11 אירועים חריגים"), "11 אירועים חריגים");
  assert.equal(whyText("2 אירועים"), "2 אירועים");
});

test("rules: the list text and the live preview, with one in the singular", () => {
  assert.equal(describeRule({ kind: "type", params: { type: "violence" } }), "כל אירוע מסוג אלימות, לכל תלמיד");
  assert.equal(describeRule({ kind: "count", params: { type: "threat", n: 3, days: 30 } }), "לפחות 3 אירועים מסוג איום לאותו תלמיד, בתוך 30 ימים");
  assert.equal(describeRule({ kind: "count", params: { type: "threat", n: 1, days: 1 } }), "לפחות אירוע אחד מסוג איום לאותו תלמיד, בתוך יום אחד");
  assert.equal(describeRule({ kind: "level", params: { min_level: 3 } }), 'תלמיד שעולה לרמת סיכון "בסיכון" ומעלה');
  assert.equal(rulePreview({ kind: "type", params: { type: "harassment" } }), "תקבלו התראה בכל פעם שמתועד אירוע מסוג הטרדה, על כל תלמיד שמופיע בו.");
  assert.equal(rulePreview({ kind: "count", params: { type: "violence", n: 2, days: 14 } }), "תקבלו התראה כשלתלמיד אחד יהיו 2 אירועים מסוג אלימות בתוך 14 ימים.");
  assert.equal(rulePreview({ kind: "level", params: { min_level: 4 } }), 'תקבלו התראה כשרמת הסיכון של תלמיד תעלה ל"חייב התערבות" ומעלה.');
});

test("count rule limits match the server's (1-50 events, 1-365 days)", () => {
  assert.equal(ruleProblem("count", "3", "30"), null);
  assert.equal(ruleProblem("count", "0", "30"), RULE_RANGE_ERROR);
  assert.equal(ruleProblem("count", "51", "30"), RULE_RANGE_ERROR);
  assert.equal(ruleProblem("count", "3", "366"), RULE_RANGE_ERROR);
  assert.equal(ruleProblem("count", "2.5", "30"), RULE_RANGE_ERROR);
  assert.equal(ruleProblem("count", "", "30"), RULE_RANGE_ERROR);
  assert.equal(ruleProblem("type", "", ""), null);
});

test("permissions: every one in exactly one group, each with an explanation", () => {
  const grouped = PERMISSION_GROUPS.flatMap((g) => g.keys);
  assert.deepEqual([...grouped].sort(), Object.keys(PERMISSIONS).sort());
  assert.equal(new Set(grouped).size, grouped.length);
  for (const k of grouped) assert.ok(PERMISSION_HELP[k], k);
});

test("staff counts and the no-review explanation", () => {
  assert.equal(staffCountText(0), "אין אנשי צוות");
  assert.equal(staffCountText(1), "איש צוות אחד");
  assert.equal(staffCountText(4), "4 אנשי צוות");
  assert.match(noReviewRightsText("סגנית מנהלת"), /\(סגנית מנהלת\)/);
  assert.doesNotMatch(noReviewRightsText("x"), /ישירות/);
});
