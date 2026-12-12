import { test } from "node:test";
import assert from "node:assert/strict";
import { failedText, lowerWarning, moreText, siblingNote, splitQueue, withKept } from "./review.ts";
import { waitingOnly } from "./home.ts";
import type { QueueItem } from "./records.ts";

const q = (id: number, over: Partial<QueueItem> = {}): QueueItem => ({
  id, status: "pending_review", student_id: id, student_name: `ת${id}`, class_name: "ז1", kind: "incident", incident_id: id,
  level: 2, escalate: false, why: [], dimensions: null, patterns: null, created_at: "2026-01-01T00:00:00Z", ...over,
});

test("a card just reviewed stays in its place after it left the server's queue", () => {
  const high = q(1, { level: 4 });
  const low = q(2, { level: 1 });
  assert.deepEqual(withKept([low], [high]).map((x) => x.id), [1, 2]);
});

test("a kept card still in the server's queue is not shown twice", () => {
  assert.deepEqual(withKept([q(1), q(2)], [q(1)]).map((x) => x.id), [1, 2]);
});

test("queue order: escalated, then level high to low, then oldest; failed last", () => {
  const out = withKept([
    q(1, { status: "failed", level: null }),
    q(2, { level: 2, created_at: "2026-01-02T00:00:00Z" }),
    q(3, { level: 2, created_at: "2026-01-01T00:00:00Z" }),
    q(4, { level: 4 }),
    q(5, { level: 1, escalate: true }),
  ], []);
  assert.deepEqual(out.map((x) => x.id), [5, 4, 3, 2, 1]);
});

test("failed assessments are not waiting: they are counted and listed apart", () => {
  const items = [q(1), q(2, { status: "failed", level: null }), q(3)];
  assert.equal(waitingOnly(items).length, 2);
  const { waiting, failed } = splitQueue(items);
  assert.deepEqual(waiting.map((x) => x.id), [1, 3]);
  assert.deepEqual(failed.map((x) => x.id), [2]);
  assert.equal(failedText(1), "הערכה אחת לא הושלמה");
  assert.equal(failedText(5), "לא הושלמו 5 הערכות");
});

test("lowering warning only when the chosen level is below the level in the file", () => {
  assert.equal(lowerWarning(4, 3, false), 'אישור ההצעה יוריד את הרמה בתיק מ"חייב התערבות" ל"בסיכון".');
  assert.equal(lowerWarning(4, 2, true), 'השמירה תוריד את הרמה בתיק מ"חייב התערבות" ל"קיים סיכון פוטנציאלי".');
  assert.equal(lowerWarning(3, 3, false), null);
  assert.equal(lowerWarning(2, 4, false), null);
  assert.equal(lowerWarning(null, 1, false), null);
  assert.equal(lowerWarning(undefined, 1, false), null);
});

test("several waiting assessments of one student: the newest replaces the older ones", () => {
  const old = q(1, { student_id: 7, created_at: "2026-01-01T00:00:00Z" });
  const recent = q(2, { student_id: 7, created_at: "2026-02-01T00:00:00Z" });
  const other = q(3, { student_id: 8 });
  const all = [old, recent, other];
  assert.match(siblingNote(all, recent) ?? "", /^לתלמיד יש 2 הערכות ממתינות, וזו החדשה/);
  assert.match(siblingNote(all, old) ?? "", /וזו לא החדשה/);
  assert.equal(siblingNote(all, other), null);
});

test("show-more button: ten at a time, singular for one", () => {
  assert.deepEqual(moreText(13), { button: "הצגת 10 הערכות נוספות", rest: "נותרו עוד 13 הערכות ממתינות." });
  assert.deepEqual(moreText(3), { button: "הצגת 3 הערכות נוספות", rest: "נותרו עוד 3 הערכות ממתינות." });
  assert.deepEqual(moreText(1), { button: "הצגת הערכה נוספת אחת", rest: "נותרה עוד הערכה ממתינה אחת." });
});
