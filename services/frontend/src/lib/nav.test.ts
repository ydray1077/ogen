import { test } from "node:test";
import assert from "node:assert/strict";
import { isActive, navItems, recordActive, recordLabel } from "./nav.ts";

const ALL = ["incident.create", "session.create", "incident.edit", "student.view", "steps.record", "assessment.review",
  "plan.create", "alerts.receive", "alerts.red_flag", "roles.manage", "school.manage"];
const without = (...p: string[]) => ALL.filter((x) => !p.includes(x));
const labels = (perms: string[]) => navItems(perms).map((i) => i.label);

test("each demo role sees exactly the items of the spec", () => {
  assert.deepEqual(labels(without("roles.manage")), ["בית", "תלמידים", "תור בדיקה", "התראות", "תקנון בית הספר"]);
  assert.deepEqual(labels(without("roles.manage", "assessment.review", "session.create")), ["בית", "תלמידים", "התראות", "תקנון בית הספר"]);
  assert.deepEqual(labels(["incident.create", "student.view", "alerts.receive", "plan.create", "steps.record"]),
    ["בית", "תלמידים", "התראות", "תקנון בית הספר"]);
  assert.deepEqual(labels(["roles.manage", "school.manage", "student.view"]), ["בית", "תלמידים", "תקנון בית הספר", "תפקידים והרשאות"]);
});

test("alerts show with either alert permission, and only then", () => {
  assert.ok(labels(["alerts.red_flag"]).includes("התראות"));
  assert.ok(labels(["alerts.receive"]).includes("התראות"));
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
