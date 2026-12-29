import { test } from "node:test";
import assert from "node:assert/strict";
import { chooseFirstText, dialOptions, inForce, isolateName, modeLabel, nearestOption, oldPlansNote, planSteps, quoteParts, schoolSteps, stepGroups, tidyParts, tidyText, unmarkedSourcesNote, uploadProblem } from "./plan.ts";

test("steps are the must and must-not lines, in the order the agent ranked them", () => {
  const lines = [
    { kind: "must_not", text: "א" }, { kind: "draft", text: "ט" }, { kind: "must", text: "ב" },
    { kind: "recommended", text: "ר" }, { kind: "must", text: "ג" },
  ];
  assert.deepEqual(planSteps(lines).map((l) => l.text), ["א", "ב", "ג"]);
});

test("steps are grouped by when they are due, and numbered on across the groups", () => {
  const steps = [{ t: "א", when: "now" }, { t: "ב", when: "today" }, { t: "ג", when: "today" }, { t: "ד", when: "later" }];
  assert.deepEqual(stepGroups(steps).map((g) => [g.title, g.start, g.steps.map((s) => s.t).join("")]),
    [["מיד", 1, "א"], ["עוד היום", 2, "בג"], ["בשבועות הבאים", 4, "ד"]]);
});

test("a plan from before steps were timed is one list with no titles", () => {
  assert.deepEqual(stepGroups([{ t: "א" }, { t: "ב", when: null }]).map((g) => [g.title, g.start, g.steps.length]), [[null, 1, 2]]);
  assert.deepEqual(stepGroups([]), []);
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
  assert.match(modeLabel("full"), /את כולו/);
  assert.match(modeLabel("search"), /מחפשת/);
  assert.doesNotMatch(modeLabel("full") + modeLabel("search"), /סוכן/);
});

const SRC = { chunk_id: 1, quote: "ק", circular_number: "492", circular_title: "ח", section: "1", section_title: "ס", collection: "circulars" as const, publisher: "" };

test("dial: general at 12, then authoritative 3, responsible 6, therapeutic 9", () => {
  const plan = {
    recommendation: { text: "כללי", hats: ["therapeutic"], sources: [SRC] },
    lines: [
      { ...SRC, kind: "draft" as const, hat: "therapeutic" as const, text: "טיפולי" },
      { ...SRC, kind: "must" as const, text: "חובה" },
      { ...SRC, kind: "draft" as const, hat: "authoritative" as const, text: "סמכותי" },
    ],
  };
  const opts = dialOptions(plan);
  assert.deepEqual(opts.map((o) => [o.key, o.label, o.angle]), [
    ["general", "כללית", 0], ["authoritative", "סמכותית", 90], ["responsible", "אחראית", 180], ["therapeutic", "טיפולית", 270],
  ]);
  assert.equal(opts[0].text, "כללי");
  assert.equal(opts[1].text, "סמכותי");
  assert.equal(opts[2].text, null);                 // no draft for this tone: greyed out
  assert.equal(opts[3].sources[0].chunk_id, 1);
});

test("dial: a drag snaps to the nearest position that has a recommendation", () => {
  const opts = [
    { key: "general", angle: 0, text: "א" }, { key: "authoritative", angle: 90, text: "ב" },
    { key: "responsible", angle: 180, text: null }, { key: "therapeutic", angle: 270, text: "ד" },
  ];
  assert.equal(nearestOption(opts, 80), "authoritative");
  assert.equal(nearestOption(opts, 350), "general");
  assert.equal(nearestOption(opts, 300), "therapeutic");
  assert.equal(nearestOption(opts, 175), "authoritative");  // responsible is empty: the nearest available wins
});

test("tidyText collapses PDF gaps: spaces, tabs and blank lines", () => {
  assert.equal(tidyText("א  \t ב\n\n\n\n\nג"), "א ב\n\nג");
  assert.equal(tidyText("א \n  ב\r\n\r\n\r\nג"), "א\nב\n\nג");
  assert.equal(tidyText("א\n\nב"), "א\n\nב");
});

test("tidyParts cleans each part after the split, so the marks stay on the same words", () => {
  const raw = "\n\nפתיחה   רגילה\n\n\n\n" + "המשפט   התומך" + "\n\n\n\nסוף  \n\n";
  const parts = quoteParts(raw, [[raw.indexOf("המשפט"), raw.indexOf("התומך") + "התומך".length]]);
  assert.deepEqual(tidyParts(parts), [
    { text: "פתיחה רגילה\n\n", mark: false }, { text: "המשפט התומך", mark: true }, { text: "\n\nסוף", mark: false },
  ]);
});

test("tidyParts keeps at most one blank line and one space across a part boundary", () => {
  assert.deepEqual(tidyParts([{ text: "א\n\n", mark: false }, { text: "\n\nב ", mark: true }, { text: " ג", mark: false }]), [
    { text: "א\n\n", mark: false }, { text: "ב ", mark: true }, { text: "ג", mark: false },
  ]);
  assert.deepEqual(tidyParts([{ text: "  ", mark: false }]), [{ text: "", mark: false }]);
});

test("regulations page: older plans, the disabled upload's reason, file names isolated left to right", () => {
  assert.equal(oldPlansNote("11.12.2026, 23:39"),
    "תוכניות שנבנו לפני 11.12.2026, 23:39 אינן כוללות את התקנון. כדי לכלול אותו, בנו תוכנית מעודכנת בתיק התלמיד.");
  assert.equal(chooseFirstText(true), "בחרו קובץ כדי להחליף.");
  assert.equal(chooseFirstText(false), "בחרו קובץ כדי להעלות.");
  assert.equal(isolateName("תקנון.pdf"), "\u2066תקנון.pdf\u2069");
});

test("the recommendation's sources dialog explains passages without marks, and only then", () => {
  assert.equal(unmarkedSourcesNote([{ quote: "א" }, { quote: "ב", highlights: [] }]),
    "בקטעים האלה לא סומנו משפטים מסוימים. ההמלצה נשענת על הקטעים כולם.");
  assert.equal(unmarkedSourcesNote([{ quote: "אבג", highlights: null }]),
    "בקטע הזה לא סומנו משפטים מסוימים. ההמלצה נשענת על הקטע כולו.");
  // A bad span (outside the quote) marks nothing, so it still counts as unmarked.
  assert.match(unmarkedSourcesNote([{ quote: "אבג", highlights: [[10, 20]] }]) ?? "", /לא סומנו/);
  assert.equal(unmarkedSourcesNote([{ quote: "א" }, { quote: "אבג", highlights: [[0, 2]] }]), null);
});
