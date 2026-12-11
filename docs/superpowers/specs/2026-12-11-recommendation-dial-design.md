# Recommendation tone dial — short design (approved 2026-12-11)

**Why:** staff choose the tone of the recommendation themselves instead of reading one fixed text.

**Approaches:** (A, chosen) the dial shows what each plan already stores — the general recommendation and the one
short recommendation per tone (the "drafts"); frontend only, instant, no extra model call. (B, rejected) a full
4-line recommendation per tone from the agent: an extra model call per plan and a longer wait.

**Design**
- Plan screen: the recommendation is hidden behind a button "קבל המלצה". Clicking it opens a round dial with four
  positions: כללית at 12, סמכותית at 3, אחראית at 6, טיפולית at 9. The needle starts at כללית.
- The needle moves by dragging (snaps to the nearest position), by clicking a label, or with the arrow keys
  (radio group). The text and the sources button below follow the chosen position.
- A tone the agent wrote no draft for is greyed out and cannot be chosen.
- The "טיוטות לפי טונציה" section is removed (the dial replaces it). Plans with no recommendation keep the old view.
- Pure helpers in `src/lib/plan.ts` (`dialOptions`, `nearestOption`), unit-tested.
- Branch `recommendation-dial`, merged into plan-v2 after the user checks it.
