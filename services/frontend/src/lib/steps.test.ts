import { test } from "node:test";
import assert from "node:assert/strict";
import { stepErrorText } from "./steps.ts";
import { errorText } from "./labels.ts";

test("422 on a step explains text and date", () => {
  assert.match(stepErrorText(422, "VALIDATION"), /תאריך/);
  assert.match(stepErrorText(422, "FUTURE_DATE"), /עתיד/);
});

test("step not found or student no longer on the entry are explained", () => {
  assert.match(stepErrorText(404, "STUDENT_NOT_ON_INCIDENT"), /כבר לא מופיע בתיעוד/);
  assert.match(stepErrorText(404, "STEP_NOT_FOUND"), /לא נמצא/);
});

test("other errors fall back to the general text", () => {
  assert.equal(stepErrorText(403, "FORBIDDEN"), errorText(403));
});
