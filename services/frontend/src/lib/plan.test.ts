import { test } from "node:test";
import assert from "node:assert/strict";
import { inForce, modeLabel, planSteps, quoteParts, schoolSteps, uploadProblem } from "./plan.ts";

test("steps are the must and must-not lines, in the order the agent ranked them", () => {
  const lines = [
    { kind: "must_not", text: "א" }, { kind: "draft", text: "ט" }, { kind: "must", text: "ב" },
    { kind: "recommended", text: "ר" }, { kind: "must", text: "ג" },
  ];
  assert.deepEqual(planSteps(lines).map((l) => l.text), ["א", "ב", "ג"]);
});

test("quote splits into plain and highlighted parts", () => {
  assert.deepEqual(quoteParts("אבגדהוזח", [[2, 4], [6, 8]]), [
    { text: "אב", mark: false }, { text: "גד", mark: true }, { text: "הו", mark: false }, { text: "זח", mark: true },
  ]);
});

test("overlapping, unsorted and out-of-range highlights are merged and clamped", () => {
  assert.deepEqual(quoteParts("אבגדהו", [[3, 9], [1, 4], [5, 2]]), [
    { text: "א", mark: false }, { text: "בגדהו", mark: true },
  ]);
});

test("no highlights: the quote as is", () => {
  assert.deepEqual(quoteParts("אבג", undefined), [{ text: "אבג", mark: false }]);
});

test("in-force date in Israeli format", () => {
  assert.equal(inForce("2022-07-31"), "31.7.2022");
  assert.equal(inForce(null), "");
});

test("school steps are the lines from the school regulations, kept apart from the circular steps", () => {
  const lines = [{ kind: "must", text: "א" }, { kind: "school", text: "ת" }, { kind: "draft", text: "ט" }, { kind: "school", text: "ש" }];
  assert.deepEqual(schoolSteps(lines).map((l) => l.text), ["ת", "ש"]);
  assert.deepEqual(planSteps(lines).map((l) => l.text), ["א"]);
});

test("upload check: allowed formats, old .doc and size", () => {
  assert.equal(uploadProblem("תקנון.pdf", 1000), null);
  assert.equal(uploadProblem("scan.JPEG", 1000), null);
  assert.match(uploadProblem("old.doc", 1000) ?? "", /DOCX/);
  assert.match(uploadProblem("x.xlsx", 1000) ?? "", /PDF/);
  assert.match(uploadProblem("big.pdf", 11 * 1024 * 1024) ?? "", /10/);
  assert.match(uploadProblem("", 0) ?? "", /בחרו/);
});

test("mode label says how the agent reads the regulations", () => {
  assert.match(modeLabel("full"), /במלואו/);
  assert.match(modeLabel("search"), /חיפוש/);
});
