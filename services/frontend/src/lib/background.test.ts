import { test } from "node:test";
import assert from "node:assert/strict";
import { backgroundErrorText, backgroundProblem, savedMeanwhile } from "./background.ts";
import { errorText, PERMISSION_GROUPS, PERMISSION_HELP, PERMISSIONS } from "./labels.ts";

test("up to 5,000 characters, spaces around the text not counted", () => {
  assert.equal(backgroundProblem(""), null);
  assert.equal(backgroundProblem("א".repeat(5000) + "\n  "), null);
  assert.match(backgroundProblem("א".repeat(5012)) ?? "", /12 תווים/);
});

test("a refusal with someone else's text gives that text back", () => {
  const saved = { text: "נוסח שמור", version: 3, updated_at: "2026-12-29T10:00:00Z", updated_by_name: "רונית לוי" };
  assert.deepEqual(savedMeanwhile("BACKGROUND_CHANGED", saved), saved);
  assert.equal(savedMeanwhile("BACKGROUND_CHANGED", {}), null);
  assert.equal(savedMeanwhile("FORBIDDEN", saved), null);
});

test("errors are explained, others fall back to the general text", () => {
  assert.match(backgroundErrorText(422), /5,000/);
  assert.match(backgroundErrorText(409), /רעננו/);
  assert.equal(backgroundErrorText(403), errorText(403));
});

test("the permission has a name, an explanation and a place on the roles page", () => {
  assert.equal(PERMISSIONS["student.background"], "עריכת רקע אישי");
  assert.ok(PERMISSION_HELP["student.background"]);
  assert.ok(PERMISSION_GROUPS.some((g) => g.keys.includes("student.background")));
});
