import { test } from "node:test";
import assert from "node:assert/strict";
import { jerusalemToIso } from "./time.ts";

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
