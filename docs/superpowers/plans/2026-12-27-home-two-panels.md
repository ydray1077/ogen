# Home two panels: implementation plan

**Goal:** the home page in the spec. **Spec:** `docs/superpowers/specs/2026-12-27-home-two-panels-design.md`
**Stack:** Next.js server component, plain CSS, `node --test`. No new dependencies.

**Constraints:** RTL with logical properties only; no student file loads; copy in Hebrew; targets at least 44px.

**Review focus:** counts of 0 and 1 (Hebrew singular); more than 8 students; empty queue with open red flags;
failed queue load; alert about several students.

- [x] 1. `lib/home.ts`: `panelTitle(n, none, one, many): { count: number | null; text: string }` (count only from 2 up) and
  `reviewHref(id): string` = `/review#assessment-{id}`. Remove `homePrimary`. Tests first in `home.test.ts`.
- [x] 2. `app/page.tsx`: the panels, stretched-link rows, red-flags row; load alerts also for reviewers with `alerts.red_flag`.
- [x] 3. `review/ReviewList.tsx`: `id="assessment-{id}"` on each card, clear of the sticky bar when scrolled to.
- [x] 4. `globals.css`: `.home` text scale, `.panel-title`, `.row-link` rows with hover and focus; remove the unused stat tiles.
- [x] 5. Tests, lint, type check, then a browser check as counselor and principal: desktop, phone, hover, keyboard.
