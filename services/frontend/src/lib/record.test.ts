import { test } from "node:test";
import assert from "node:assert/strict";
import { hasUnsaved, hebrewList, missingParts, missingText, type RecordDraft, pickerResults } from "./record.ts";

const draft = (over: Partial<RecordDraft> = {}): RecordDraft => ({
  kind: "incident", date: "2026-12-12", time: "10:00", students: [{ id: 1, name: "דנה" }], roles: { 1: "target" },
  types: ["violence"], description: "תיאור", ...over,
});

test("a complete incident has nothing missing", () => {
  assert.deepEqual(missingParts(draft()), []);
  assert.equal(missingText(draft()), null);
});

test("an incident needs students, a role for each, a type and a description", () => {
  const d = draft({ students: [], roles: {}, types: [], description: "  " });
  assert.deepEqual(missingParts(d), ["students", "types", "description"]);
  assert.equal(missingText(d), "חסר כדי לשמור: תלמיד אחד לפחות, סוג האירוע ותיאור האירוע.");
});

test("a missing role names the student, or counts them", () => {
  assert.equal(missingText(draft({ roles: {} })), "חסר כדי לשמור: תפקיד באירוע לדנה.");
  const two = draft({ students: [{ id: 1, name: "דנה" }, { id: 2, name: "רון" }], roles: {} });
  assert.equal(missingText(two), "חסר כדי לשמור: תפקיד באירוע ל־2 תלמידים.");
});

test("a session needs no types and no roles, and its text is a summary", () => {
  const d = draft({ kind: "session", roles: {}, types: [], description: "" });
  assert.deepEqual(missingParts(d), ["description"]);
  assert.equal(missingText(d), "חסר כדי לשמור: סיכום השיחה.");
});

test("an empty date or time is missing", () => {
  assert.deepEqual(missingParts(draft({ time: "" })), ["when"]);
});

test("hebrew lists join the last item with a prefixed and", () => {
  assert.equal(hebrewList([]), "");
  assert.equal(hebrewList(["א"]), "א");
  assert.equal(hebrewList(["א", "ב"]), "א וב");
  assert.equal(hebrewList(["א", "ב", "ג"]), "א, ב וג");
});

test("student picker: nothing before typing, at most eight results, and how many more", () => {
  const many = Array.from({ length: 12 }, (_, i) => ({ id: i, name: `דנה ${i}`, class_name: i < 6 ? "ז1" : "ח2" }));
  assert.deepEqual(pickerResults(many, "  "), { shown: [], more: 0, total: 0 });
  const r = pickerResults(many, "דנה");
  assert.equal(r.shown.length, 8);
  assert.equal(r.more, 4);
  assert.equal(r.total, 12);
  assert.equal(pickerResults(many, "ח2").shown.length, 6);
  assert.equal(pickerResults(many, "ח2").more, 0);
});

test("unsaved: anything the user entered, but not the prefilled time or the student the form opened with", () => {
  const empty = draft({ students: [], roles: {}, types: [], description: "" });
  assert.equal(hasUnsaved(empty, null), false);
  assert.equal(hasUnsaved({ ...empty, date: "2026-01-02", time: "08:00" }, null), false);
  assert.equal(hasUnsaved({ ...empty, students: [{ id: 5, name: "א" }] }, 5), false);
  assert.equal(hasUnsaved({ ...empty, students: [{ id: 5, name: "א" }] }, null), true);
  assert.equal(hasUnsaved({ ...empty, description: "  " }, null), false);
  assert.equal(hasUnsaved({ ...empty, description: "שיחה" }, null), true);
  assert.equal(hasUnsaved({ ...empty, types: ["violence"] }, null), true);
  assert.equal(hasUnsaved({ ...empty, students: [{ id: 5, name: "א" }], roles: { 5: "target" } }, 5), true);
  // A role left behind by a student no longer chosen is not input that would be lost.
  assert.equal(hasUnsaved({ ...empty, roles: { 7: "target" } }, null), false);
});
