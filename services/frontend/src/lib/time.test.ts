import { test } from "node:test";
import assert from "node:assert/strict";
import { ageText, jerusalemNow, jerusalemToIso } from "./time.ts";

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

test("an alert's age in words appears only after 7 days", () => {
  const now = Date.parse("2026-12-12T10:00:00Z");
  const ago = (days: number) => new Date(now - days * 86_400_000).toISOString();
  assert.equal(ageText(ago(0), now), null);
  assert.equal(ageText(ago(7), now), null);
  assert.equal(ageText(ago(7.5), now), null);
  assert.equal(ageText(ago(8), now), "לפני 8 ימים");
  assert.equal(ageText(ago(13), now), "לפני 13 ימים");
  assert.equal(ageText(ago(14), now), "לפני שבועיים");
  assert.equal(ageText(ago(21), now), "לפני 3 שבועות");
  assert.equal(ageText(ago(29), now), "לפני 4 שבועות");
  assert.equal(ageText(ago(30), now), "לפני חודש");
  assert.equal(ageText(ago(65), now), "לפני חודשיים");
  assert.equal(ageText("2026-08-09T09:00:00Z", now), "לפני 4 חודשים");
  assert.equal(ageText(ago(365), now), "לפני שנה");
  assert.equal(ageText(ago(800), now), "לפני שנתיים");
  assert.equal(ageText(ago(1200), now), "לפני 3 שנים");
});

test("a bad or future date has no age", () => {
  const now = Date.parse("2026-12-12T10:00:00Z");
  assert.equal(ageText("not a date", now), null);
  assert.equal(ageText("2027-01-01T00:00:00Z", now), null);
});
