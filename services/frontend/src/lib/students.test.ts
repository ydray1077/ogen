import { test } from "node:test";
import assert from "node:assert/strict";
import { classList, filterStudents, needsAttention, shownText, sortStudents, studentProblems, studentsHref } from "./students.ts";

const st = (id: number, name: string, class_name: string, level: number | null) => ({ id, name, class_name, level });

const ALL = [
  st(1, "דנה לוי", "ח1", 2), st(2, "אלון מזרחי", "ז2", 4), st(3, "יעל דהן", "ט1", null), st(4, "בן כהן", "ז1", 3),
  st(5, "אביטל שפירא", "ז1", 3), st(6, "חנן שושן", "ט2", 1), st(7, "גיל עמר", "ז10", null),
];

test("classes come from the data, in school order, including ט1 and ט2", () => {
  assert.deepEqual(classList(ALL), ["ז1", "ז2", "ז10", "ח1", "ט1", "ט2"]);
  assert.deepEqual(classList([]), []);
});

test("default order: level high to low, not assessed last, then class and name", () => {
  assert.deepEqual(sortStudents(ALL).map((s) => s.id), [2, 5, 4, 1, 6, 7, 3]);
});

test("filters: class, needs attention, part of a name, and all together", () => {
  assert.deepEqual(filterStudents(ALL, { className: "ז1" }).map((s) => s.id), [4, 5]);
  assert.deepEqual(filterStudents(ALL, { attention: true }).map((s) => s.id), [2, 4, 5]);
  assert.deepEqual(filterStudents(ALL, { query: "  כהן " }).map((s) => s.id), [4]);
  assert.deepEqual(filterStudents(ALL, { className: "ז1", attention: true, query: "אביטל" }).map((s) => s.id), [5]);
  assert.equal(filterStudents(ALL, {}).length, ALL.length);
  assert.ok(needsAttention({ level: 3 }) && !needsAttention({ level: null }));
});

test("count line: singular, plural, filtered", () => {
  assert.equal(shownText(7, 7), "7 תלמידים");
  assert.equal(shownText(1, 1), "תלמיד אחד");
  assert.equal(shownText(0, 0), "אין תלמידים");
  assert.equal(shownText(3, 7), "מוצגים 3 מתוך 7");
  assert.equal(shownText(1, 7), "מוצג תלמיד אחד מתוך 7");
  assert.equal(shownText(0, 7), "אין תוצאות מתוך 7");
});

test("chip links keep the other chip", () => {
  assert.equal(studentsHref(null, false), "/students");
  assert.equal(studentsHref(null, true), "/students?attention=1");
  assert.equal(studentsHref("ז1", true), `/students?class_name=${encodeURIComponent("ז1")}&attention=1`);
});

test("adding a student: each field says what is wrong with it", () => {
  assert.deepEqual(studentProblems("דנה לוי", "ז1"), {});
  assert.deepEqual(studentProblems("  ", ""), { name: "כתבו שם מלא.", className: "כתבו כיתה, למשל ז1." });
  assert.deepEqual(studentProblems(" דנה ", "ז1"), { name: "כתבו שם פרטי ושם משפחה." });
  assert.deepEqual(studentProblems("א " + "ב".repeat(119), "ז".repeat(21)),
    { name: "השם ארוך מדי: עד 120 תווים.", className: "שם הכיתה ארוך מדי: עד 20 תווים." });
});
