# Treatment Steps Log Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Staff keep an editable log of treatment steps for each entry and student. The plan agent treats past entries with steps as handled: no new immediate duties for them, but they stay in the history.

**Architecture:**
- **records:** a new `treatment_steps` table, two endpoints, and steps embedded in the file response.
- **agent:** `anonymize(..., with_steps=True)` for the plan graph only. The analyze step marks concerns `handled`, and duties skip them.
- **frontend:** a fourth table column, with add and edit forms (server actions).

**Tech Stack:** FastAPI, SQLAlchemy 2, Postgres, LangGraph, Bedrock, Next.js 16.

**Spec:** `docs/superpowers/specs/2026-12-10-treatment-steps-design.md`

## Global Constraints
- **Step text:** 1–2000 characters after strip.
- **taken_on:** a date, defaulting to today (Asia/Jerusalem). A future date is rejected with 422 `FUTURE_DATE`.
- **Permission:** `steps.record`. Seeded to מנהלת, סגנית מנהלת, יועצת and רכזת, not to מנהל מערכת. Hebrew label: "תיעוד צעדי טיפול".
- **Editing:** the author, or anyone with `incident.edit`. No delete.
- **Scope:** steps change neither risk assessment nor its file text.
- **UI copy:** Hebrew. Column header "צעדים שננקטו", buttons "הוספת צעד" and "עריכה".

## Review Focus
- **A student not on the entry:** a step for a student who isn't on the entry returns 404 `STUDENT_NOT_ON_INCIDENT` (Task 1 test).
- **Steps on a multi-student entry:** a step written for student A does not appear in student B's file for the same entry (Task 1 test).
- **Staff names in step text:** they are anonymized before the model sees them (Task 2 test).
- **A file with no steps at all:** the file text shows "צעדים שננקטו: אין" and the plan still builds (Task 2 test).
- **An old file without the `steps` key** (an older records service): the agent treats it as no steps and does not crash (Task 2 test).

---

### Task 1: records — steps table, endpoints, file

**Files:**
- Modify: `services/records/models.py` (class `TreatmentStep`), `permissions.py`, `seed.py` (רכזת gets `steps.record`), `routes/students.py` (FileIncident.steps)
- Create: `services/records/routes/steps.py`, registered in `main.py`
- Test: `services/records/tests/test_steps.py`
- Regenerate: `contracts/openapi/records.json`

**Interfaces:**
- Produces:
  - `POST /incidents/{incident_id}/students/{student_id}/steps` with body `{text, taken_on?}` returns 201 and the step.
  - `PUT /steps/{step_id}` with body `{text, taken_on}` returns 200 and the step.
  - Step JSON: `{id, text, taken_on: "YYYY-MM-DD", author_id, author_name, updated_at: str|null}`.
  - `FileIncident.steps: list[Step]`, ordered by taken_on, then id.

- [ ] **Step 1: Write the failing tests**:
  - `test_add_step_shows_in_file`
  - `test_add_step_needs_permission` (403 for מנהל מערכת)
  - `test_step_for_student_not_on_incident_404`
  - `test_steps_are_per_student` (entry with students 1 and 2; a step for 1 is absent from 2's file)
  - `test_author_can_edit` (updated_at set)
  - `test_other_without_incident_edit_403` (רכזת edits the יועצת's step)
  - `test_editor_with_incident_edit_can_edit`
  - `test_text_validation_422` (empty, 2001 characters)
  - `test_future_date_422`
  - `test_default_taken_on_is_today`
  - `test_write_is_access_logged`
- [ ] **Step 2:** Run `uv run pytest -q tests/test_steps.py`. Expected: they fail.
- [ ] **Step 3: Implement.**
  - The table is created by `create_all`, since it is new, so no migration is needed.
  - `permissions.ALL` gains `steps.record`, and the seed's known-permissions logic adds it to existing roles.
- [ ] **Step 4:** Run the full suite. Expected: all pass. Then export OpenAPI.
- [ ] **Step 5:** Commit.

### Task 2: agent — the plan reads steps and treats handled concerns

**Files:**
- Modify: `services/agent/anonymize.py` (adds the `with_steps: bool = False` param), `plan_graph.py` (passes `with_steps=True` and carries `handled` per concern into duties), `skills/plan-analyze.md`, `skills/plan-duties.md`, `skills/plan-recommend.md`
- Test: `services/agent/tests/test_anonymize.py`, `tests/test_plan_graph.py`

**Interfaces:**
- Consumes: `FileIncident.steps` from Task 1. A missing key means `[]`.
- Produces:
  - Under each entry line, the file text adds `  צעדים שננקטו: <YYYY-MM-DD> <text>; <YYYY-MM-DD> <text>`, or `  צעדים שננקטו: אין`.
  - A concern is `{title, type, query, handled: bool}`. A missing or non-bool `handled` becomes false.

- [ ] **Step 1: Write the failing tests**:
  - `test_steps_in_text_only_when_asked`
  - `test_step_staff_names_anonymized`
  - `test_no_steps_says_none`
  - `test_missing_steps_key_is_none`
  - `test_handled_concern_listed_as_handled_in_duties_prompt` (the duties prompt contains "טופלה" for the handled concern)
  - `test_risk_text_has_no_steps`
- [ ] **Step 2:** Run them. Expected: they fail.
- [ ] **Step 3: Implement.**
  - **Prompts:** analyze sets `handled` from the log. Duties: "for a handled concern that is not part of the latest entry, write no immediate must lines; prohibitions and the latest entry are unaffected". Recommend: "you may build on past handling".
- [ ] **Step 4:** Run `uv run pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit.

### Task 3: eval cases r06/r07

**Files:**
- Modify: `services/agent/eval/recommend_cases.yaml` (incidents may carry `steps`), `eval/run_recommend.py` (adds a `must_not_cite` check: no must line cites those circulars)

- [ ] **Step 1: Add the cases.**
  - **r06:** a past sexual remark 30 days ago with steps ("היועצת שוחחה עם התלמיד והוריו, נבנתה תוכנית מעקב"), plus a fight today. `must_cite` is the violence circular, `must_not_cite` is the sexual-harm circular.
  - **r07:** the same without steps. `must_cite` includes the sexual-harm circular.
- [ ] **Step 2:** Run all cases on the server (real model). Expected: 7/7, or the failures are reported.
- [ ] **Step 3:** Commit.

### Task 4: frontend — the steps column

**Files:**
- Create: `services/frontend/src/app/students/[id]/StepsCell.tsx` (client component: list, add form, inline edit)
- Modify: `src/lib/records.ts` (types), `src/lib/labels.ts` (permission label), `src/app/students/[id]/actions.ts` (`addStep` and `editStep` server actions), `page.tsx` (fourth column)

- [ ] **Step 1: Implement.**
  - **Each step** shows as `{date} · {author}: {text}`, with "(נערך)" when updated_at is set.
  - **"עריכה"** shows when `me.staff_id === author` or the viewer has `incident.edit`. This needs `author_id` in the step JSON, so add it in Task 1.
  - **"הוספת צעד"** shows only with `steps.record`.
- [ ] **Step 2:** Run `npm run lint` and `npm run build`. Expected: both clean.
- [ ] **Step 3:** Commit, deploy, and check in the browser that a step is added and edited on the server.
