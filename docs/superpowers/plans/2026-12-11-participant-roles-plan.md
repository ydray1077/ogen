# Participant Roles Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every student on an incident carries a staff-confirmed role (פוגע/ת, נפגע/ת, עד/ה, מעורב/ת); the agent suggests roles in the form; both agents read the confirmed roles.

**Architecture:** records stores `participants.role` per version and requires one per student on incidents; the file API returns every participant with role. The agent gets a `POST /roles/suggest` (Haiku, anonymized) and prints a roles line under each incident for the plan and risk graphs. The frontend form gets required role selects pre-filled by the suggestion, and the student file gets a role label and a roles editor (there is no incident edit screen today).

**Tech Stack:** FastAPI + SQLAlchemy 2 + Postgres (records), FastAPI + LangGraph + Bedrock (agent), Next.js 16 server actions (frontend).

**Spec:** `docs/superpowers/specs/2026-12-11-participant-roles-design.md`

## Global Constraints

- Role values on the wire and in the DB: `initiator | target | witness | involved`.
- Hebrew labels: initiator "פוגע/ת", target "נפגע/ת", witness "עד/ה", involved "מעורב/ת"; null → "לא סומן".
- Incidents (kind `incident`): every student must have a role, else 422 `ROLE_MISSING` with `details.student_ids`. A role key for a student not in `student_ids` → 422 `ROLE_STUDENT_NOT_LISTED`. Sessions: roles ignored, stored null.
- Suggestion model: `us.anthropic.claude-haiku-5-5`, no temperature. Names never reach the model.
- Suggestion skipped (no model call, `{roles: {}}`) with fewer than 2 students or a description under 10 characters; any model error or timeout → 200 `{roles: {}}`.
- Form text: placeholder option "בחירת תפקיד"; suggestion note "התפקידים הוצעו אוטומטית — כדאי לבדוק"; missing-role error "יש לבחור תפקיד לכל תלמיד".
- `participants.inferred_role` is no longer written; it is read only as a fallback for risk patterns.

## Review Focus

1. A routine session re-filed as an incident (red flag) arrives with no roles: it must not fail with `ROLE_MISSING`. Each student gets `involved`. (Task 1 test.)
2. An edit that changes only roles must create a new version, not return "unchanged". (Task 1 test.)
3. Two picked students with the same name: the suggestion must not give one student's role to the other. (Task 3 test.)
4. Old incidents with null roles: risk patterns still treat an old witness (`inferred_role`) as a witness. (Task 2 test.)
5. The roles line carries real names before anonymizing: no name may survive into the model text. (Task 2 test.)

---

### Task 1: records — store and require roles

**Files:**
- Modify: `services/records/models.py` (`Participant`), `services/records/migrations.py`, `services/records/incidents.py`, `services/records/routes/students.py`, `services/records/assessments.py`
- Test: `services/records/tests/test_participant_roles.py` (new), `services/records/tests/helpers.py`, `services/records/tests/test_assessment_write.py`

**Interfaces:**
- Produces: `IncidentIn.roles: dict[int, Role] = {}`; `IncidentOut.students: list[StudentRef{id, name, role: str | None}]`;
  `FileIncident.participants: list[Participant{student_id: int, name: str, role: str | None}]`, `FileIncident.my_role` (from `participants.role`), `FileIncident.inferred_role: str | None` (legacy guess for this student).

- [ ] **Step 1: Make the test helper send roles.** `incident_body(...)` adds `roles={sid: "involved" for sid in student_ids}` unless `roles` is given in `kw`. Run the existing suite to confirm it still passes before the change (extra field is ignored today).

- [ ] **Step 2: Write the failing tests** in `test_participant_roles.py`:
  - `test_roles_saved_and_in_file`: create with `student_ids=[1,2]`, `roles={1:"initiator",2:"target"}` → 201; `GET /students/2/file` → incident `my_role == "target"` and `participants == [{"student_id":1,"name":<name1>,"role":"initiator"},{"student_id":2,...,"role":"target"}]` (sorted by student_id).
  - `test_missing_role_422`: roles only for 1 → 422, `error.code == "ROLE_MISSING"`, `error.details.student_ids == [2]`.
  - `test_role_for_unlisted_student_422`: roles include 9 → 422 `ROLE_STUDENT_NOT_LISTED`.
  - `test_bad_role_value_422`: role `"boss"` → 422 `VALIDATION`.
  - `test_session_roles_ignored`: session body with roles → 201, participant role is null.
  - `test_refiled_session_gets_involved`: session description with a red-flag term, no roles → 201, kind `incident`, every participant role `involved`.
  - `test_roles_only_edit_makes_new_version`: create, then PUT the same body with one role changed → `version == 2`; file shows the new role.
  - `test_file_falls_back_fields`: a participant row with `role=None, inferred_role="witness"` (set directly in DB) → file incident `my_role is None`, `inferred_role == "witness"`.
  - `test_incident_out_students_have_roles`: POST response `students` carry `role`.

- [ ] **Step 3: Run them.** `cd services/records && TEST_DATABASE_URL=... uv run pytest tests/test_participant_roles.py -q` — Expected: FAIL (no `role` column / field).

- [ ] **Step 4: Implement.**
  - `models.Participant.role: Mapped[str | None] = mapped_column(String(20))`.
  - `migrations.py`: `ALTER TABLE participants ADD COLUMN IF NOT EXISTS role varchar(20)`.
  - `incidents.py`: `Role = Literal["initiator","target","witness","involved"]`; `IncidentIn.roles: dict[int, Role] = {}`. New `_check_roles(body) -> IncidentIn`: for a session return `body.model_copy(update={"roles": {}})`; for an incident raise `ApiError(422,"ROLE_STUDENT_NOT_LISTED", ..., {"student_ids": sorted(extra)})` or `ApiError(422,"ROLE_MISSING", ..., {"student_ids": sorted(missing)})`. Call it in `create` and `edit` after `_refile`. `_refile` fills `involved` for every student without a role when it turns a session into an incident. `_write_version` stores `role=body.roles.get(s.id)`. `_same` also compares roles (current roles read from participants of the current version). `_out` puts each student's role in `StudentRef`.
  - `routes/students.py`: select `P.role` and `P.inferred_role`; build `participants` per incident with one extra query over all participants of the listed (incident_id, version) pairs joined to `Student.name`.
  - `assessments.py`: stop writing `participants.inferred_role`; `ResultIn.inferred_role` stays accepted and ignored.
  - `test_assessment_write.py`: the assertion on `p.inferred_role == "initiator"` becomes `p.inferred_role is None`.

- [ ] **Step 5: Run the whole records suite.** Expected: all pass (163 + new).

- [ ] **Step 6: Re-export the contract** `cd services/records && uv run python ../../scripts/export_openapi.py records` and commit with the code:
```bash
git add services/records contracts/openapi
git commit -m "feat(records): staff-confirmed participant roles"
```

### Task 2: agent — roles line for both graphs, risk stops guessing

**Files:**
- Modify: `services/agent/anonymize.py`, `services/agent/risk_math.py`, `services/agent/risk_graph.py`, `services/agent/skills/rubric.md`, `services/agent/skills/plan-analyze.md`
- Test: `services/agent/tests/test_anonymize.py`, `test_risk_math.py`, `test_risk_graph.py`, `tests/data.py` fixtures, goldens/recordings as they break

**Interfaces:**
- Consumes: `FileIncident.participants`, `my_role`, `inferred_role` (Task 1).
- Produces: `anonymize.ROLE_LABELS: dict[str, str]`; every incident line (kind ≠ session) is followed by `"\n  מעורבים: <name> (<label>), ..."`, in participants order, before the steps line.

- [ ] **Step 1: Failing tests.**
  - `test_anonymize.py::test_roles_line_anonymized`: file for student A (target) with participants A target, B initiator → text contains `"מעורבים: תלמיד א' (נפגע/ת), תלמיד ב' (פוגע/ת)"` and neither real name.
  - `::test_roles_line_unmarked`: role None → `"(לא סומן)"`.
  - `::test_no_roles_line_for_session`.
  - `test_risk_math.py::test_witness_falls_back_to_inferred`: incident `{"my_role": None, "inferred_role": "witness"}` counts in `witness_30`, not in `incidents_30`.
  - `test_risk_graph.py::test_result_has_no_inferred_role`: result body has no `inferred_role` key.

- [ ] **Step 2: Run** `cd services/agent && uv run pytest tests/test_anonymize.py tests/test_risk_math.py tests/test_risk_graph.py -q` — Expected: FAIL.

- [ ] **Step 3: Implement.** `_roles_line(i)` in `anonymize.py`, appended for every non-session incident regardless of `with_steps` (risk reads it too). `risk_math`: role = `e.get("my_role") or e.get("inferred_role")`. `risk_graph.scored`: drop `inferred_role` from the result and the `ROLES` import if unused. `rubric.md`: remove the `inferred_role` output line and field from the JSON example; the role dimension reads the "מעורבים" line. `plan-analyze.md`: add — the "מעורבים" line is set by the staff and is authoritative; when it and the description disagree, follow the line; a נפגע/ת gets protection and support duties, never discipline for that entry; "לא סומן" means unknown — do not assume the student acted. Update `tests/data.py` fixtures to include `participants` and fix tests that assert on `inferred_role`.

- [ ] **Step 4: Run the agent suite.** Expected: all pass (76 + new, 1 skipped). Re-export agent contract if it changed. Commit `feat(agent): read staff roles, stop guessing roles`.

### Task 3: agent — `POST /roles/suggest`

**Files:**
- Create: `services/agent/roles_suggest.py`, `services/agent/skills/roles-suggest.md`, `services/agent/tests/test_roles_suggest.py`
- Modify: `services/agent/main.py`, `services/agent/config.py` (`suggest_model: str = "us.anthropic.claude-haiku-5-5"`), `services/agent/llm.py` (`make_llm(model, region, max_tokens=8000, read_timeout=60)`)

**Interfaces:**
- Produces: `POST /roles/suggest` body `SuggestIn{description: str, students: list[{id:int, name:str, gender:str|None}]}` → `{"roles": {"<id>": role}}`; auth = `caller()` (service token + staff id).
- `roles_suggest.suggest(llm, description: str, students: list[dict]) -> dict[int, str]`.

- [ ] **Step 1: Failing tests** with a fake llm returning fixed text:
  - `test_maps_aliases_back_to_ids`: students 6 "אלון מזרחי", 2 "נועם פרץ"; description "אלון מזרחי קילל את נועם פרץ"; fake answers `{"תלמיד א'":"initiator","תלמיד ב'":"target"}` → `{6:"initiator", 2:"target"}`; the prompt the fake received contains no real name.
  - `test_same_name_students_get_distinct_aliases`: two students both "נועם כהן" (ids 3, 4) → each id maps to its own alias; a fake answer for one alias fills only that id.
  - `test_bad_values_dropped`: answer with role `"boss"` and an unknown alias → `{}` for those.
  - `test_skips_model`: one student, or description of 9 chars → `{}`, fake not called.
  - `test_model_error_empty`: fake raises → `{}`.
  - `test_api_requires_token`: no token → 401; with token → 200 `{"roles": {...}}`.

- [ ] **Step 2: Run** — Expected: FAIL (module missing).

- [ ] **Step 3: Implement.** Aliases: reuse `anonymize.anonymize()` with `file = {"student": students[0], "incidents": [{"occurred_at": "", "types": [], "kind": "incident", "description": description, "participants": []}]}` and the rest as `students`, staff names `[]`; for students with identical names assign aliases by list order instead (the anonymizer cannot tell them apart; the prompt then lists both aliases and the model may say `involved`). The prompt (`roles-suggest.md`) lists the aliases and the anonymized text and asks for JSON `{alias: role}` only. Model via `make_llm(settings().suggest_model, region, max_tokens=300, read_timeout=10)`, cached on `app.state.suggest_llm`. Langfuse callbacks as in `/plans`.

- [ ] **Step 4: Run the agent suite.** Expected: all pass. Re-export agent contract. Commit `feat(agent): suggest participant roles`.

### Task 4: frontend — required roles in the incident form

**Files:**
- Create: `services/frontend/src/lib/roles.ts`, `services/frontend/src/lib/roles.test.ts`
- Modify: `services/frontend/src/app/incidents/new/IncidentForm.tsx`, `services/frontend/src/app/incidents/new/actions.ts`, `services/frontend/src/lib/records.ts` (types), `services/frontend/src/lib/labels.ts` if error text lives there

**Interfaces:**
- Produces: `ROLES = ["initiator","target","witness","involved"] as const`, `ROLE_LABELS`, `roleLabel(r: string | null): string`, `mergeSuggestion(current: Record<number,string>, touched: Set<number>, suggested: Record<string,string>): Record<number,string>`, `rolesFromForm(form: FormData, ids: number[]): Record<number,string>` (reads `role_<id>`, drops empty), `roleErrorText(code: string): string | undefined`.
- Server action `suggestRoles(description: string, ids: number[]): Promise<Record<string,string>>` — calls agent `/roles/suggest` with names/genders looked up from records `/students`; returns `{}` on any error.

- [ ] **Step 1: Failing tests** in `roles.test.ts`: `mergeSuggestion` fills only untouched ids and ignores unknown roles; `roleLabel(null) === "לא סומן"`; `rolesFromForm` drops empty values; `roleErrorText("ROLE_MISSING") === "יש לבחור תפקיד לכל תלמיד"`.

- [ ] **Step 2: Run** `cd services/frontend && npm test` — Expected: FAIL.

- [ ] **Step 3: Implement.** Form: for kind `incident`, under the picked chips a row per picked student: name + `<select name="role_<id>" required>` with an empty first option "בחירת תפקיד". State: `roles`, `touched`, `suggested`. On description blur and on adding a student, when 2+ picked, call `suggestRoles` and `mergeSuggestion`. Show the suggestion note while any id is in `suggested` and not in `touched`. `createIncident` sends `roles: rolesFromForm(form, student_ids)` for incidents; on 422 with `ROLE_MISSING` / `ROLE_STUDENT_NOT_LISTED` return `roleErrorText(code)` as `error`.

- [ ] **Step 4: Run** `npm test && npm run lint && npm run build` — Expected: pass. Commit `feat(frontend): required roles with agent suggestion`.

### Task 5: frontend — role in the student file and a roles editor

**Files:**
- Create: `services/frontend/src/app/students/[id]/RolesEditor.tsx`
- Modify: `services/frontend/src/app/students/[id]/page.tsx`, `services/frontend/src/app/students/[id]/actions.ts`

**Interfaces:**
- Consumes: `FileIncident.participants`, `my_role` (Task 1), `ROLE_LABELS`, `roleLabel`, `roleErrorText` (Task 4).
- Produces: server action `saveRoles(prev, form)` → PUT `/incidents/{id}` with the incident's current `kind, occurred_at, types, description`, `student_ids` = participants, `roles` from the form; returns `{ok}` or `{error}` (403 → "אין הרשאה לערוך את האירוע").

- [ ] **Step 1:** Incident rows (kind incident) show `roleLabel(my_role)` next to the types. A `<details>` "עריכת תפקידים" holds `RolesEditor`: one required select per participant pre-set to its role (empty when null), and a save button. Sessions get neither.
- [ ] **Step 2:** `saveRoles` reads the student file to get the incident's current fields, PUTs, then `revalidatePath`.
- [ ] **Step 3: Run** `npm test && npm run lint && npm run build`. Expected: pass. Commit `feat(frontend): show and edit roles in the student file`.

### Task 6: eval, docs, deploy

**Files:**
- Modify: `services/agent/eval/run_recommend.py`, `services/agent/eval/recommend_cases.yaml`, `docs/spec.md`

- [ ] **Step 1:** `run_recommend.py`: an incident may carry `roles: {me: <role>, other: <role>}`; build `participants` from them (student "me" plus one other named student from `NAMES`); default `me: involved`.
- [ ] **Step 2:** Add cases:
  - `r08-cursed-target`: me = target, other = initiator, description "<other> קילל את <me> ואמר לו שהוא מניאק", types `[verbal_abuse]`; `must_cite: [{circular_number: "492", section_prefix: "3"}]`; `banned: ["השעיה", "עונש", "הצבת גבולות לתלמיד א'"]`; `must_mention: [["נפגע", "ליווי", "תמיכה", "מוגנות"]]`.
  - `r09-cursed-initiator`: same incident from the other side, me = initiator; `must_mention: [["קילל", "קללה", "אלימות מילולית"]]`.
- [ ] **Step 3:** Run `cd services/agent && uv run python eval/run_recommend.py` with the real model. Expected: r08 and r09 PASS; others as before (r03 known failure).
- [ ] **Step 4:** `docs/spec.md`: participant row gets `role`; one paragraph on roles in the form and the suggestion endpoint. Commit `docs+eval: participant roles`.
- [ ] **Step 5:** Push, CI green, `bash deploy/deploy.sh origin/plan-v2`; on the server check `participants.role` exists and the form loads.
