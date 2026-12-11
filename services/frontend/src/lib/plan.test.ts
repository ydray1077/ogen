import { test } from "node:test";
import assert from "node:assert/strict";
import { planSteps } from "./plan.ts";

test("steps are the must and must-not lines, in the order the agent ranked them", () => {
  const lines = [
    { kind: "must_not", text: "א" }, { kind: "draft", text: "ט" }, { kind: "must", text: "ב" },
    { kind: "recommended", text: "ר" }, { kind: "must", text: "ג" },
  ];
  assert.deepEqual(planSteps(lines).map((l) => l.text), ["א", "ב", "ג"]);
});
