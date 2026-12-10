import { test } from "node:test";
import assert from "node:assert/strict";
import { errorText } from "./labels.ts";

test("the general 422 text says nothing about step dates", () => {
  assert.doesNotMatch(errorText(422), /תאריך/);
});
