# Alerts Area Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The alerts area belongs to the principal: escalations and rules reach only its members, red flags reach the members and the counselor (in her review queue), and the principal adds members by name.

**Architecture:** One module in records (`alert_area.py`) decides membership and recipients; `auth` adds a virtual permission `alerts.member` to members so the API guards and the frontend use one flag. The frontend swaps `alerts.receive` for `alerts.member`, adds a members tab, red flag cards at the top of the review queue, and urgent sorting.

**Tech Stack:** FastAPI + SQLAlchemy + PostgreSQL (records), Next.js 16 server components (frontend), node:test.

**Spec:** `docs/superpowers/specs/2026-12-12-alerts-area-design.md`

## Global Constraints

- Permissions: add `alerts.manage` (label "ניהול אזור ההתראות"); remove `alerts.receive`; keep `alerts.red_flag`. `alerts.member` is virtual: never in `permissions.ALL`, never stored.
- Notes, verbatim: "הועבר לאזור ההתראות של ההנהלה" (demo migration), "הוסר מאזור ההתראות" (member removed).
- Help texts, verbatim: `alerts.manage` → "רואה את כל ההתראות ומחליט מי עוד מצוות בית הספר רואה אותן."; `alerts.red_flag` → "מקבל דגלים אדומים מיד, בראש תור הבדיקה."
- Seed never undoes admin edits (existing rule in `seed.py`).
- Hebrew RTL UI; no new dependencies.

## Review Focus

- An owner deactivated: escalations must still reach someone (fallback to `assessment.review` holders) — test in Task 1.
- Adding a member twice, or adding the owner: idempotent, no duplicate alert copies — test in Task 2.
- A counselor who is also added as a member: red flags show on the alerts page, not twice — test in Task 4 (`redFlagsInQueue`).
- Removing a member while they hold open red flags: red flags stay open for them — test in Task 2.
- A deploy on a database with old `alerts.receive` rows and old open escalations: the migration runs once and is idempotent — test in Task 3.

---

### Task 1: Membership and recipients

**Files:**
- Create: `services/records/alert_area.py`
- Modify: `services/records/models.py` (table `AlertMember`, column `Alert.level`), `permissions.py`, `migrations.py` (create table / add column), `auth.py` (virtual permission), `assessments.py` (`escalation_alerts` recipients + level), `incidents.py` (`_red_flag_recipients`), `rules.py` (`_rules` members only), `routes/alerts.py` (guard, `level` in AlertOut), `routes/alert_rules.py` (guard), `routes/review.py` (pass final level)
- Test: `services/records/tests/test_alert_area.py`, update `tests/test_alerts.py`, `tests/test_assessment_write.py`

**Interfaces:**
- Produces: `alert_area.owners(session) -> list[int]`, `alert_area.members(session) -> list[int]` (owners ∪ alert_members ∪ fallback), `alert_area.is_member(session, staff_id: int) -> bool`, `alert_area.red_flag_recipients(session) -> list[int]` (members ∪ active `alerts.red_flag` holders); `models.AlertMember(staff_id, added_by, created_at)`; `Alert.level: int | None`; `assessments.escalation_alerts(session, a, why_text, level: int)`.

- [ ] **Step 1: Failing tests** in `test_alert_area.py`:
  - `test_only_the_owner_is_a_member_by_default`: after seed, `members == [principal]`; `/me` of principal has `alerts.member`, counselor's doesn't.
  - `test_escalation_goes_to_members_only`: agent result with `escalate=True` → alerts only for principal; alert `level == 4` when result level 4.
  - `test_red_flag_goes_to_members_and_red_flag_holders`: red-flag incident → alerts for principal and counselor, not coordinator.
  - `test_no_owner_falls_back_to_reviewers`: deactivate principal → escalation reaches counselor (holds `assessment.review`).
  - `test_rules_need_membership`: counselor `GET /alert-rules` → 403; `GET /alerts` → 200 (red flag holder).
- [ ] **Step 2:** Run `uv run pytest -q tests/test_alert_area.py` → FAIL.
- [ ] **Step 3:** Implement. `auth.load_staff` returns perms plus `alerts.member` when `is_member`. Alerts guard: `alerts.member` or `alerts.red_flag`. Rules guard: `alerts.member`. `rules._rules` filters owners to members. Reviewer escalation passes `body.final_level`.
- [ ] **Step 4:** Run full records suite → PASS (update old tests that used `alerts.receive`).
- [ ] **Step 5:** Commit `feat(records): the alerts area — membership and recipients`.

### Task 2: Members API

**Files:**
- Create: `services/records/routes/alert_members.py` (register in `main.py`)
- Test: `services/records/tests/test_alert_area.py`

**Interfaces:**
- Produces: `GET /alerts/members` → `{"owners": [Member], "members": [Member], "staff": [Member]}` where `Member = {id, name, role, added_by: str | None}` and `staff` = active staff not yet in the area; `POST /alerts/members {staff_id}` → the GET body; `DELETE /alerts/members/{staff_id}` → the GET body. All need `alerts.manage`.

- [ ] **Step 1: Failing tests:** `test_owner_adds_member_who_gets_open_alerts` (vice added → `/me` has `alerts.member`, gets one copy of each open escalation and red flag, deduplicated); `test_adding_twice_is_idempotent`; `test_removing_closes_escalations_keeps_red_flags` (note "הוסר מאזור ההתראות"); `test_members_api_needs_manage` (counselor → 403); `test_owner_cannot_be_removed` (DELETE owner → 409).
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** PASS. **Step 5:** commit `feat(records): the principal manages who sees the alerts`.

### Task 3: Migration, seed, demo

**Files:**
- Modify: `services/records/seed.py`, `migrations.py`
- Test: `services/records/tests/test_seed.py`

- [ ] **Step 1: Failing test** `test_area_migration_once`: a DB with an old open escalation for the counselor and `alerts.red_flag` on the vice role → after `seed.run` twice: counselor's escalation `overridden` with "הועבר לאזור ההתראות של ההנהלה", vice role has no `alerts.red_flag`, vice is a member (added by the principal), principal role has `alerts.manage`, counselor and vice roles don't.
- [ ] **Step 2:** FAIL. **Step 3:** `ROLES` excludes `alerts.manage` from counselor and vice; a one-time step guarded by `AppMeta("alerts_area")`. **Step 4:** PASS. **Step 5:** re-export `contracts/openapi/records.json`; commit `feat(records): move the demo school to the principal's alerts area`.

### Task 4: Frontend

**Files:**
- Modify: `src/lib/nav.ts` (`canSeeAlerts` → `alerts.member`), `src/lib/alerts.ts` (`alertKindsFor`, `isUrgent`, `redFlagsInQueue`), `src/lib/home.ts` (`sortAlerts` urgent-first), `src/lib/labels.ts` (labels, groups), `src/lib/records.ts` (`Alert.level`), `src/components/Nav.tsx`, `src/components/AlertTabs.tsx` (members tab, `canManage`), `src/app/alerts/page.tsx`, `src/app/alerts/AlertList.tsx` (red level 4 card; export `AlertCard`), `src/app/page.tsx`, `src/app/review/page.tsx` (red flags on top), `src/app/settings/alerts/page.tsx` (guard)
- Create: `src/app/alerts/members/page.tsx`, `src/app/alerts/members/MembersForm.tsx`, `src/app/alerts/members/actions.ts`
- Test: `src/lib/alerts.test.ts`, `src/lib/home.test.ts`, `src/lib/nav.test.ts`

**Interfaces:**
- Produces: `isUrgent(a: Alert): boolean` (red flag, or escalation with `level === 4`); `sortAlerts` puts urgent first, each group newest first; `redFlagsInQueue(perms: string[], alerts: Alert[]): Alert[]` (open red flags when not `alerts.member`, else `[]`).

- [ ] **Step 1: Failing tests:** `isUrgent` cases; `sortAlerts([old red flag, new level-4 escalation, newer level-2 escalation])` → `[level-4, red flag, level-2]`; `redFlagsInQueue` returns `[]` for a member; `navItems` shows "התראות" only with `alerts.member`.
- [ ] **Step 2:** `npm test` FAIL. **Step 3:** implement. **Step 4:** `npm run lint && npm test && npm run build` PASS. **Step 5:** commit `feat(frontend): the principal's alerts area, members tab, red flags in the queue`.

### Task 5: Ship

- [ ] Full records + frontend suites, contract diff clean; whole-branch review; merge `alerts-area` into main (user approval); after deploy, check on the server: principal and vice see the area, counselor sees red flags in the queue and no escalations.
