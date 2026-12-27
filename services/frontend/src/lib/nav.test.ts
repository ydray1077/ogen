import { test } from "node:test";
import assert from "node:assert/strict";
import { isActive, navItems, recordActive, recordLabel } from "./nav.ts";

const ALL = ["incident.create", "session.create", "incident.edit", "student.view", "steps.record", "assessment.review",
  "plan.create", "alerts.manage", "alerts.member", "alerts.red_flag", "roles.manage", "school.manage"];
const without = (...p: string[]) => ALL.filter((x) => !p.includes(x));
const labels = (perms: string[]) => navItems(perms).map((i) => i.label);

test("each demo role sees exactly the items of the spec", () => {
  assert.deepEqual(labels(without("roles.manage")), ["בית", "תלמידים", "הערכות ואירועים", "התראות", "תקנון בית הספר"]);
  // the vice: in the alerts area (added by the principal)
  assert.deepEqual(labels(without("roles.manage", "assessment.review", "session.create", "alerts.manage", "alerts.red_flag")),
    ["בית", "תלמידים", "התראות", "תקנון בית הספר"]);
  // the counselor: outside the area; her red flags are in the review queue
  assert.deepEqual(labels(without("roles.manage", "alerts.manage", "alerts.member")), ["בית", "תלמידים", "הערכות ואירועים", "תקנון בית הספר"]);
  assert.deepEqual(labels(["incident.create", "student.view", "plan.create", "steps.record"]),
    ["בית", "תלמידים", "תקנון בית הספר"]);
  assert.deepEqual(labels(["roles.manage", "school.manage", "student.view"]), ["בית", "תלמידים", "תקנון בית הספר", "תפקידים והרשאות"]);
});

test("alerts show to members of the alerts area only", () => {
  assert.ok(!labels(["alerts.red_flag"]).includes("התראות"));
  assert.ok(labels(["alerts.member"]).includes("התראות"));
  assert.ok(!labels(["student.view"]).includes("התראות"));
});

test("the record button label follows the two permissions", () => {
  assert.equal(recordLabel(["incident.create", "session.create"]), "תיעוד אירוע או שיחה");
  assert.equal(recordLabel(["incident.create"]), "תיעוד אירוע");
  assert.equal(recordLabel(["session.create"]), "תיעוד שיחה");
  assert.equal(recordLabel(["student.view"]), null);
});

test("active item: home only on /, alerts also on the rules page, no false prefix", () => {
  const byKey = Object.fromEntries(navItems(ALL).map((i) => [i.key, i.match]));
  assert.ok(isActive("/", byKey.home));
  assert.ok(!isActive("/students", byKey.home));
  assert.ok(isActive("/students/12", byKey.students));
  assert.ok(isActive("/settings/alerts", byKey.alerts));
  assert.ok(isActive("/admin/roles", byKey.roles));
  assert.ok(!isActive("/reviewer", byKey.review));
});

test("on the record form the record button is the current page, and no main item (not even home) is", () => {
  const items = navItems(ALL);
  for (const path of ["/incidents/new", "/incidents/12/edit"]) {
    assert.ok(recordActive(path));
    assert.deepEqual(items.filter((i) => isActive(path, i.match)).map((i) => i.key), []);
  }
  assert.ok(!recordActive("/"));
  assert.ok(!recordActive("/incidentsx"));
  assert.deepEqual(items.filter((i) => isActive("/", i.match)).map((i) => i.key), ["home"]);
});
