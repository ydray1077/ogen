import { test } from "node:test";
import assert from "node:assert/strict";
import { failedText, fileLevel, lowerWarning, moreText, reviewOutcome, siblingNote, splitQueue, withKept } from "./review.ts";
import { waitingOnly } from "./home.ts";
import type { QueueItem } from "./records.ts";

const q = (id: number, over: Partial<QueueItem> = {}): QueueItem => ({
  id, status: "pending_review", student_id: id, student_name: `ת${id}`, class_name: "ז1", kind: "incident", incident_id: id,
  level: 2, escalate: false, why: [], dimensions: null, patterns: null, created_at: "2026-01-01T00:00:00Z", ...over,
});

test("a card just reviewed stays in its place after it left the server's queue", () => {
  const high = q(1, { level: 4 });
  const low = q(2, { level: 1 });
  assert.deepEqual(withKept([low], [high], [1, 2]).map((x) => x.id), [1, 2]);
});

test("a saved card is not re-sorted: it stays right after the card that was above it", () => {
  // Shown: 1, 2, 3, 4. Card 1 was decided; the refreshed queue also has a new, more urgent item 9.
  const items = [q(2, { level: 3 }), q(3, { level: 3 }), q(4, { level: 2 }), q(9, { level: 4, escalate: true })];
  const kept = [q(1, { level: 4 })];
  assert.deepEqual(withKept(items, kept, [1, 2, 3, 4]).map((x) => x.id), [1, 9, 2, 3, 4]);
  // Card 3 decided too (order as shown then): both stay where they were.
  assert.deepEqual(withKept([q(2, { level: 3 }), q(4, { level: 2 })], [q(1, { level: 4 }), q(3, { level: 3 })], [1, 2, 3, 4])
    .map((x) => x.id), [1, 2, 3, 4]);
  // Even when its sort keys would put it lower down (an escalation decided, now under a newer escalation).
  assert.deepEqual(withKept([q(5, { escalate: true, level: 4 }), q(6)], [q(7, { level: 1 })], [7, 6, 5]).map((x) => x.id), [7, 5, 6]);
});

test("a saved card whose upper neighbours are gone goes first; one never shown goes last", () => {
  assert.deepEqual(withKept([q(3)], [q(2)], [1, 2, 3]).map((x) => x.id), [2, 3]);
  assert.deepEqual(withKept([q(3)], [q(2)], []).map((x) => x.id), [3, 2]);
});

test("the outcome that replaces the decision box", () => {
  const sug = { level: 3, escalate: false };
  assert.deepEqual(reviewOutcome({ done: true, status: "changed", level: 2, escalate: false }, { level: 2, escalate: false }, sug),
    { ok: true, changed: true, level: 2, newEscalation: false });
  assert.deepEqual(reviewOutcome({ done: true, status: "confirmed", level: 3, escalate: false }, { level: 3, escalate: false }, sug),
    { ok: true, changed: false, level: 3, newEscalation: false });
  // Without a status from the server: what was sent against the suggestion.
  assert.deepEqual(reviewOutcome({ done: true }, { level: 3, escalate: true }, sug),
    { ok: true, changed: true, level: 3, newEscalation: true });
  assert.deepEqual(reviewOutcome({ error: "כבר נבדקה", conflict: true }, sug, sug), { ok: false, message: "כבר נבדקה" });
  // Other errors stay in the decision box.
  assert.equal(reviewOutcome({ error: "תקלה" }, sug, sug), null);
  assert.equal(reviewOutcome({}, sug, sug), null);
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

test("the file's level: what this page just saved wins, and a student missing from the loaded levels shows none", () => {
  const loaded = { 1: 2, 2: null };
  assert.equal(fileLevel(loaded, {}, 1), 2);
  assert.equal(fileLevel(loaded, {}, 2), null);
  // Saved on this page: every card of the student shows the new level, also when the page had none for it.
  assert.equal(fileLevel(loaded, { 1: 1 }, 1), 1);
  assert.equal(fileLevel(loaded, { 3: 4 }, 3), 4);
  // After a refresh the saved student may be gone from the loaded levels: no stale "טרם הוערך".
  assert.equal(fileLevel(loaded, {}, 3), undefined);
  assert.equal(fileLevel(null, {}, 1), undefined);
  // Without loaded levels the line is never shown, before or after a save.
  assert.equal(fileLevel(null, { 1: 3 }, 1), undefined);
});
