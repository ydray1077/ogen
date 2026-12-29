import { test } from "node:test";
import assert from "node:assert/strict";
import {
  countText, describeRule, errorText, levelLabel, levelOption, noReviewRightsText, PERMISSION_GROUPS, PERMISSION_HELP, PERMISSIONS,
  hasSameRule, permissionSummary, ruleProblem, rulePreview, RULE_RANGE_ERROR, RULES_WHEN, staffCountText, whyLine, whyParts, whyText, type Rule,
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
  assert.equal(rulePreview({ kind: "type", params: { type: "harassment" } }), "תקבלו התראה על כל אירוע חדש מסוג הטרדה, אחת לכל תלמיד שמופיע בו.");
  assert.equal(rulePreview({ kind: "count", params: { type: "violence", n: 2, days: 14 } }),
    "תקבלו התראה כשתלמיד יגיע ל־2 אירועים מסוג אלימות בתוך 14 ימים. אירועים נוספים באותה תקופה לא ישלחו התראה נוספת.");
  assert.equal(rulePreview({ kind: "count", params: { type: "threat", n: 1, days: 1 } }),
    "תקבלו התראה כשתלמיד יגיע לאירוע אחד מסוג איום בתוך יום אחד. אירועים נוספים באותה תקופה לא ישלחו התראה נוספת.");
  assert.equal(rulePreview({ kind: "level", params: { min_level: 4 } }),
    'תקבלו התראה כשבדיקת הערכה תעלה את רמת הסיכון של תלמיד ל"חייב התערבות" ומעלה, ולא שוב כל עוד היא נשארת שם.');
  assert.equal(rulePreview({ kind: "level", params: { min_level: 1 } }),
    "תקבלו התראה כשבדיקת הערכה קובעת לתלמיד רמת סיכון בפעם הראשונה, בכל רמה. בבדיקות הבאות שלו לא תישלח התראה.");
});

test("the page's one sentence on when a rule fires: per student, once when the condition starts to hold", () => {
  assert.match(RULES_WHEN, /כל תלמיד בבית הספר בנפרד/);
  assert.match(RULES_WHEN, /ולא שוב כל עוד המצב רק נמשך/);
  assert.doesNotMatch(RULES_WHEN, /בכל פעם|פעם אחת/);
  const kinds: Pick<Rule, "kind" | "params">[] = [{ kind: "type", params: { type: "violence" } },
    { kind: "count", params: { type: "violence", n: 3, days: 30 } }, { kind: "level", params: { min_level: 3 } }];
  for (const r of kinds) assert.doesNotMatch(rulePreview(r), /בכל פעם|פעם אחת/);
});

test("an identical rule is found; the server's 30-day default counts as 30", () => {
  const mine: Pick<Rule, "kind" | "params">[] = [
    { kind: "count" as const, params: { type: "violence", n: 3, days: 30 } },
    { kind: "type" as const, params: { type: "threat" } },
    { kind: "level" as const, params: { min_level: 3 } },
  ];
  assert.equal(hasSameRule(mine, { kind: "count", params: { type: "violence", n: "3", days: "30" } }), true);
  assert.equal(hasSameRule([{ kind: "count", params: { type: "violence", n: 3 } }], { kind: "count", params: { type: "violence", n: 3, days: 30 } }), true);
  assert.equal(hasSameRule(mine, { kind: "count", params: { type: "violence", n: 3, days: 14 } }), false);
  assert.equal(hasSameRule(mine, { kind: "count", params: { type: "threat", n: 3, days: 30 } }), false);
  assert.equal(hasSameRule(mine, { kind: "type", params: { type: "threat" } }), true);
  assert.equal(hasSameRule(mine, { kind: "type", params: { type: "violence" } }), false);
  assert.equal(hasSameRule(mine, { kind: "level", params: { min_level: "3" } }), true);
  assert.equal(hasSameRule(mine, { kind: "level", params: { min_level: 2 } }), false);
  assert.equal(hasSameRule(mine, { kind: "level", params: { min_level: 1 } }), false);
  assert.equal(hasSameRule([{ kind: "level", params: { min_level: 1 } }], { kind: "level", params: { min_level: "1" } }), true);
  assert.equal(hasSameRule([], { kind: "type", params: { type: "threat" } }), false);
});

test("a role's summary names what it lacks, everything, or (when more than five are missing) what it has", () => {
  const all = Object.keys(PERMISSIONS);
  assert.equal(permissionSummary(all), "כל ההרשאות");
  assert.equal(permissionSummary(all.filter((k) => !["roles.manage", "assessment.review", "session.create"].includes(k))),
    "בלי: תיעוד שיחה, בדיקת הערכות, ניהול תפקידים והרשאות");
  assert.equal(permissionSummary(all.filter((k) => k !== "school.manage")), "בלי: ניהול תקנון בית הספר");
  assert.equal(permissionSummary(["roles.manage", "student.view"]), "כולל: צפייה בתיקי תלמידים, ניהול תפקידים והרשאות");
  assert.equal(permissionSummary(all.slice(0, -5)), "בלי: " + all.slice(-5).map((k) => PERMISSIONS[k]).join(", "));
  assert.equal(permissionSummary(all.slice(0, -6)), "כולל: " + all.slice(0, -6).map((k) => PERMISSIONS[k]).join(", "));
  assert.equal(permissionSummary([]), "אין הרשאות");
  assert.equal(permissionSummary(["unknown.permission"]), "אין הרשאות");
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

test("reasons: labels that read naturally, quotes from the records in ״…״", () => {
  assert.deepEqual(whyParts({ dimension: "severity", text: "קילל את נועם" }), { label: "חומרת האירוע", text: "קילל את נועם", quoted: true });
  assert.equal(whyLine({ dimension: "severity", text: "יעל דהן הרביצה ליעל מזרחי" }), "חומרת האירוע: ״יעל דהן הרביצה ליעל מזרחי״");
  assert.equal(whyLine({ dimension: "frequency", text: "1 אירועים חריגים ב-30 הימים האחרונים" }), "תדירות: אירוע חריג אחד ב-30 הימים האחרונים");
  // The one reason of a model dimension written by the system, not quoted.
  assert.equal(whyLine({ dimension: "red_flag_signs", text: "דגל אדום בתיק" }), "סימני סכנה: דגל אדום בתיק");
  assert.equal(whyLine({ dimension: "role", text: "דחף אותו" }), "התפקיד באירוע: ״דחף אותו״");
  assert.equal(whyParts({ dimension: "unknown", text: "x" }).label, "unknown");
});
