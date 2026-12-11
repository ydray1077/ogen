# Plan screen layout — short design (approved 2026-12-11)

**Why:** staff read the recommendation first; the circular duties are the checklist behind it, most important first.

**Approaches:** (A, chosen by the user) the agent ranks "must" and "must not" together by importance; the screen
keeps that order. (B, rejected) the screen shows all "must" then all "must not" — a critical prohibition would
always sit below every duty.

**Design**
- Agent (`skills/plan-duties.md`): return all lines as one list ordered from the most to the least important,
  "must" and "must_not" interleaved (e.g. "do not leave the student alone" may be 2nd). Limits unchanged (8 / 5).
  The graph and records already keep the list order.
- Screen (`PlanSection.tsx`): header and version line as today, then the recommendation card, then a
  `<details>` (closed) titled `צעדים לפי חוזרי מנכ"ל (N)` holding an ordered list of the must/must_not lines in
  saved order, each with a chip "חובה" or "אסור", the entry line and the source button; then the existing
  `טיוטות לפי טונציה` details. Plans saved before this change show in their saved order (musts first).
- Pure helper `planSteps(lines)` in `src/lib/plan.ts` (filters must/must_not, keeps order), unit-tested.

**Checks:** agent test that a mixed order from the model is saved as given; frontend test for `planSteps`;
eval r01–r09 on the real model, no new failures.
