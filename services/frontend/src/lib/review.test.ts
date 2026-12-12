import { test } from "node:test";
import assert from "node:assert/strict";
import { withKept } from "./review.ts";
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
