import { test } from "node:test";
import assert from "node:assert/strict";
import { jerusalemNow, jerusalemToIso } from "./time.ts";

test("winter time is UTC+2", () => {
  assert.equal(jerusalemToIso("2026-12-08", "14:50"), "2026-12-08T12:50:00.000Z");
});

test("summer time is UTC+3", () => {
  assert.equal(jerusalemToIso("2026-07-01", "09:00"), "2026-07-01T06:00:00.000Z");
});

test("bad input gives null", () => {
  assert.equal(jerusalemToIso("", "09:00"), null);
  assert.equal(jerusalemToIso("2026-13-40", "09:00"), null);
});

test("the default 'when' is Israel wall-clock time, whatever the device's zone", () => {
  assert.deepEqual(jerusalemNow(new Date("2026-12-08T22:30:00Z")), { date: "2026-12-09", time: "00:30" });
  assert.deepEqual(jerusalemNow(new Date("2026-07-01T06:05:00Z")), { date: "2026-07-01", time: "09:05" });
});
