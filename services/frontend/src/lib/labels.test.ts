import { test } from "node:test";
import assert from "node:assert/strict";
import { countText, errorText, levelLabel, levelOption } from "./labels.ts";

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
