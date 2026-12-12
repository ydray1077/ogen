import { test } from "node:test";
import assert from "node:assert/strict";
import { mergeSuggestion, roleErrorText, roleLabel, rolesFromForm, suggestionText } from "./roles.ts";

test("a suggestion fills only roles the user has not touched, and only known roles", () => {
  const out = mergeSuggestion({ 1: "target" }, new Set([1]), { "1": "initiator", "2": "witness", "3": "boss" });
  assert.deepEqual(out, { 1: "target", 2: "witness" });
});

test("labels, with null as not marked", () => {
  assert.equal(roleLabel("initiator"), "פוגע/ת");
  assert.equal(roleLabel(null), "לא סומן תפקיד");
});

test("roles are read from the form and empty choices dropped", () => {
  const f = new FormData();
  f.set("role_1", "target");
  f.set("role_2", "");
  assert.deepEqual(rolesFromForm(f, [1, 2]), { 1: "target" });
});

test("role errors are explained", () => {
  assert.equal(roleErrorText("ROLE_MISSING"), "יש לבחור תפקיד לכל תלמיד");
  assert.ok(roleErrorText("ROLE_STUDENT_NOT_LISTED"));
  assert.equal(roleErrorText("VALIDATION"), undefined);
});

test("the line by the save button names the roles the system suggested", () => {
  assert.equal(suggestionText([{ name: "אורין", role: "initiator" }, { name: "ביניאם", role: "target" }]),
    "המערכת הציעה תפקידים לפי התיאור: אורין: פוגע/ת; ביניאם: נפגע/ת. בדקו ושנו לפי הצורך.");
  assert.equal(suggestionText([]), "המערכת הציעה תפקידים לפי התיאור. בדקו ושנו לפי הצורך.");
});
