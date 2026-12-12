import { test } from "node:test";
import assert from "node:assert/strict";
import { attentionStudents, homePrimary, showsReviewNote, sortAlerts, sortQueue } from "./home.ts";
import type { Alert, QueueItem, Student } from "./records.ts";

const st = (id: number, level: number | null, since: string | null = null): Student =>
  ({ id, name: `s${id}`, class_name: "ז1", gender: "male", level, level_since: since });

test("attention: only levels 3 and 4, level 4 first, newest first within a level", () => {
  const out = attentionStudents([
    st(1, 3, "2026-01-01T00:00:00Z"), st(2, 4, "2026-01-01T00:00:00Z"), st(3, 2), st(4, null),
    st(5, 3, "2026-03-01T00:00:00Z"), st(6, 4, "2026-02-01T00:00:00Z"), st(7, 3, null),
  ]);
  assert.deepEqual(out.map((s) => s.id), [6, 2, 5, 1, 7]);
});

const q = (id: number, o: Partial<QueueItem>): QueueItem => ({
  id, status: "pending_review", student_id: id, student_name: "", class_name: "", kind: "incident", incident_id: id,
  level: 2, escalate: false, why: null, dimensions: null, patterns: null, created_at: "2026-01-01T00:00:00Z", ...o,
});

test("queue: escalations, then level high to low, then oldest; failed last", () => {
  const out = sortQueue([
    q(1, { status: "failed", escalate: true, level: 4 }),
    q(2, { level: 2, created_at: "2026-01-02T00:00:00Z" }),
    q(3, { level: 2, created_at: "2026-01-01T00:00:00Z" }),
    q(4, { level: 4 }),
    q(5, { escalate: true, level: 1 }),
  ]);
  assert.deepEqual(out.map((i) => i.id), [5, 4, 3, 2, 1]);
});

const al = (id: number, kind: string, at: string): Alert =>
  ({ id, kind, student_id: null, incident_id: null, reason: "", status: "open", note: null, created_at: at, read_at: null });

test("alerts: red flags first, then newest", () => {
  const out = sortAlerts([al(1, "rule", "2026-01-03T00:00:00Z"), al(2, "red_flag", "2026-01-01T00:00:00Z"),
    al(3, "escalation", "2026-01-04T00:00:00Z"), al(4, "red_flag", "2026-01-02T00:00:00Z")]);
  assert.deepEqual(out.map((a) => a.id), [4, 2, 3, 1]);
});

test("home header button: only the review button, and only with a non-empty queue", () => {
  assert.equal(homePrimary(["roles.manage", "assessment.review"], 3)?.label, "לבדיקת 3 הערכות");
  assert.equal(homePrimary(["assessment.review", "incident.create"], 3)?.href, "/review");
  assert.equal(homePrimary(["assessment.review"], 1)?.label, "לבדיקת הערכה אחת");
  assert.equal(homePrimary(["assessment.review", "incident.create", "session.create"], 0), null);
  assert.equal(homePrimary(["assessment.review", "incident.create"], null), null);
  assert.equal(homePrimary(["roles.manage"], null), null);
  assert.equal(homePrimary(["incident.create", "student.view"], null), null);
  assert.equal(homePrimary([], null), null);
});

test("review note: red-flag receivers without the review permission only", () => {
  assert.equal(showsReviewNote(["alerts.red_flag", "alerts.member"]), true);
  assert.equal(showsReviewNote(["alerts.red_flag", "assessment.review"]), false);
  assert.equal(showsReviewNote(["alerts.member", "incident.create"]), false);
  assert.equal(showsReviewNote(["roles.manage"]), false);
});

test("alerts: a new level 4 escalation sits with the red flags, by time", () => {
  const esc = (id: number, level: number, at: string): Alert => ({ ...al(id, "escalation", at), level });
  const out = sortAlerts([al(1, "red_flag", "2026-01-01T00:00:00Z"), esc(2, 4, "2026-01-05T00:00:00Z"),
    esc(3, 2, "2026-01-09T00:00:00Z")]);
  assert.deepEqual(out.map((a) => a.id), [2, 1, 3]);
});
