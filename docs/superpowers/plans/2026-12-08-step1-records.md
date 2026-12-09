# Ogen Step 1: Records, Incident Logging, Red Flag, CI/CD — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Staff log in, log an incident that lands on every involved student's profile, red-flag words alert the right people at once, and all of it is deployed to EC2 with CI on every PR and CD on merge.

**Architecture:** One FastAPI service, `records`, which owns the `records` Postgres database, plus a Next.js `frontend` that calls it only from the server. Every request to records carries a service token and the acting staff id; records loads that staff member's permissions on every request. The `pending` assessments and the outbox rows are written now, so step 3 can plug the agent in without changing records' write path.

**Tech Stack:** Python 3.12, uv, FastAPI ~0.115, SQLAlchemy ~2.1, psycopg 3, pydantic-settings, bcrypt, PyYAML, pytest, httpx · Postgres 16 · Next.js 16, React 19, TypeScript · GitHub Actions · EC2 (us-east-1), systemd.

**Spec:** `docs/spec.md` (approved 2026-12-08). This plan covers build step 1. Steps 2–4 get their own plans.

## Global Constraints

- Errors are always `{"error": {"code": str, "message": str, "details": object}}`. This includes validation errors (`VALIDATION`, 422), unknown routes (`NOT_FOUND`, 404) and unhandled errors (`INTERNAL`, 500).
- The fixed permission list, verbatim: `incident.create`, `incident.edit`, `student.view`, `emotion.set`, `assessment.review`, `plan.create`, `alerts.receive`, `alerts.red_flag`, `roles.manage`.
- Every endpoint except `GET /health` and `POST /auth/login` checks a permission. A missing permission returns `403 FORBIDDEN`.
- Fictitious data only. records listens on `127.0.0.1`, and only the frontend port is public.
- Incident types, verbatim: `violence`, `harassment`, `threat`, `verbal_abuse`, `self_harm_concern`, `other`.
- Risk levels are 1–4. Step 1 stores `student.level = NULL` until a review exists, and shows it as "Not assessed".
- Work on branches and through PRs; never commit to `main`.
- Record decisions the spec left open in `services/records/docs/judgment-log_P1.md`.

## Review Focus

1. **The same student picked twice** in one incident → saved once. Test in Task 3.
2. **Red-flag words with prefixes, punctuation or niqqud attached** (`ולהתאבד,`, `לָמוּת`) → still fire. **A term in the middle of a longer word** (`ללחתוך את עצמי` is a typo, but `הלמותג` should not match `למות`) → no match. **Known false positive:** `שלמות` ("perfection") reads as ש + `למות` and fires. This is accepted on purpose (when in doubt, fire) and pinned by a test, so that any change to it is deliberate. Tests in Task 2.
3. **A future date or an empty description** (whitespace only) → `422 VALIDATION`. Test in Task 3.
4. **A role that loses a permission mid-session** → `403` on the very next request, because permissions are loaded per request and never cached in the cookie. Test in Task 1.
5. **Editing with no change**, or editing someone else's incident without `incident.edit` → `200` with no new version, and `403` respectively. Tests in Task 3.

---

### Task 0: Repository and the spec PR (needs the user)

- [ ] **Step 1:** The user creates an empty GitHub repo `ogen` and gives its URL.
- [ ] **Step 2:** On `main`, commit `README.md` (the name plus a link to `docs/spec.md`) and `.gitignore` (`.venv/ __pycache__/ .env .env.local node_modules/ .next/ *.pem`), then push.
- [ ] **Step 3:** On `spec`, commit `docs/spec.md` and this plan, push, and run `gh pr create --base main --title "Spec: Ogen"`. Tell the course staff that the topic changed.
- [ ] **Step 4:** Implementation starts on the branch `step1-records` once the staff have seen the PR.

### Task 1: records scaffold, permissions and login

**Files:**
- Create: `services/records/{pyproject.toml, config.py, db.py, models.py, errors.py, permissions.py, auth.py, main.py, seed.py, README.md, .env.example}`, `services/records/routes/auth.py`
- Test: `services/records/tests/{conftest.py, test_errors.py, test_auth.py}`

**Interfaces:**
- Config:
  - `DATABASE_URL`
  - `SERVICE_TOKENS`, in the form `frontend:<secret>,agent:<secret>`
  - `TEST_DATABASE_URL` (tests only)
- `permissions.ALL: frozenset[str]` holds the nine permissions.
- Tables:
  - `roles(id, name unique)`
  - `role_permissions(role_id, permission)`, PK on both columns, with `permission` checked against `ALL`
  - `staff(id, name, email unique, password_hash, role_id, active)`
  - `students(id, name, class_name, level int null check 1–4, level_since null)`
- `auth.Actor` is a dataclass: `service: str`, `staff_id: int | None`, `permissions: frozenset[str]`.
- `auth.actor(request) -> Actor` is a FastAPI dependency.
  - It reads `X-Service-Token` (unknown → `401 UNAUTHENTICATED`) and `X-Staff-Id`.
  - It loads the staff member and their role's permissions from the DB on every request.
  - If the staff member is missing or inactive → `401`.
- `auth.require(permission: str)` is a dependency factory. It returns the `Actor`, or raises `403 FORBIDDEN` with `details={"permission": ...}`.
- HTTP:
  - `GET /health` → `{"status":"ok"}`.
  - `POST /auth/login` `{email, password}` (service token required, no staff id) → 200 `{staff_id, name, role, permissions: [..]}`. A wrong email or password → `401 BAD_CREDENTIALS`, the same response for both.
  - `GET /me` → the same shape, for the current actor.
- `seed.py` (idempotent):
  - **Roles:**
    - `מנהלת`: all permissions except `roles.manage`.
    - `סגנית מנהלת`: like מנהלת but without `assessment.review`.
    - `יועצת`: all except `roles.manage`.
    - `רכזת`: `incident.create, student.view, alerts.receive, plan.create`.
    - `מנהל מערכת`: `roles.manage, student.view`.
  - **Staff:** one staff member per role, with password `demo1234`.
  - **Students:** 24 fictitious students in classes ז1, ז2, ח1 and ח2.

- [ ] **Step 1: Write the failing tests.** `conftest.py` recreates all tables per test on `TEST_DATABASE_URL`, runs the seed, and exposes `client` and a helper `as_staff(email)` that returns the headers.
  - `test_validation_error_format`: `POST /auth/login {}` → 422 with `error.code == "VALIDATION"`.
  - `test_unknown_route_json`: `GET /nope` → 404 with `error.code == "NOT_FOUND"`.
  - `test_login_ok_returns_permissions`: the counselor (יועצת) logs in → `"incident.create" in permissions`.
  - `test_login_bad_password` and `test_login_unknown_email`: both → 401 `BAD_CREDENTIALS` with identical bodies.
  - `test_missing_service_token_401`.
  - `test_permission_removed_takes_effect_next_request`: as the coordinator (רכזת), `GET /me` → 200. Delete the role's `student.view` row in the DB, then `GET /students` → 403. (`GET /students` comes in Task 3, so this test is marked xfail until then.)
  - `test_inactive_staff_401`.
- [ ] **Step 2:** Run `cd services/records && uv run pytest -q`. Expected: FAIL.
- [ ] **Step 3:** Implement. Hash passwords with `bcrypt`. Copy the shape of the error handlers from AgroPilot's `registry-service/errors.py`, but use the JSON format from Global Constraints.
- [ ] **Step 4:** Run `uv run pytest -q`. Expected: pass, apart from the one xfail.
- [ ] **Step 5:** Commit `feat(records): scaffold, permissions, login`.

### Task 2: Red-flag matcher

**Files:**
- Create: `services/records/red_flags.py`, `services/records/red_flags.yaml`
- Test: `services/records/tests/test_red_flags.py`

**Interfaces:**
- `red_flags.yaml` has the keys `terms` (a list of strings; a term may contain several words) and `always_flag_types: [self_harm_concern]`.
  - **The first draft has 20 terms**, under a header comment "DRAFT — must be checked by a professional".
  - **Examples of terms:** `למות`, `להתאבד`, `התאבדות`, `לפגוע בעצמי`, `לחתוך את עצמי`, `לא רוצה לחיות`, `מרביץ לי בבית`, `נוגע בי`.
- `red_flags.check(text: str, incident_type: str) -> list[str]` returns the matched terms, plus `"type:self_harm_concern"` when the type is in `always_flag_types`. An empty list means no flag.
- How matching works:
  1. **Clean the text:** strip niqqud (U+0591–U+05C7) and replace punctuation with spaces.
  2. **Match each term** with the pattern `(?<![א-ת])[והשבלכמ]{0,3}<term>(?![א-ת])`. Inside a multi-word term, a run of spaces matches `\s+`.
  3. **Negation is ignored**, as the spec says.

- [ ] **Step 1: Write the failing tests:**
  - `test_plain_term`: "הוא אמר שהוא רוצה למות" → `["למות"]`.
  - `test_prefix_and_punctuation`: "ולהתאבד, כך אמר" → `["להתאבד"]`.
  - `test_niqqud_stripped`: "לָמוּת" → `["למות"]`.
  - `test_multiword_extra_spaces`: "לא  רוצה   לחיות" → `["לא רוצה לחיות"]`.
  - `test_inside_longer_word_no_match`: "הלמותג" → `[]`.
  - `test_known_false_positive_shlemut`: "שאיפה לשלמות" → `["למות"]` (accepted; documented in `red_flags.yaml`).
  - `test_negation_still_fires`: "לא רוצה למות" → contains `"למות"`.
  - `test_type_always_flags`: neutral text with type `self_harm_concern` → `["type:self_harm_concern"]`.
  - `test_clean_text_no_flag`: "דחף ילד בהפסקה" with type `violence` → `[]`.
- [ ] **Step 2:** Run `uv run pytest tests/test_red_flags.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement. Load the YAML once when the module is imported, from a path that the env var `RED_FLAGS_FILE` can override.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit `feat(records): red-flag matcher`.

### Task 3: Incidents, profiles, alerts, access log

**Files:**
- Create: `services/records/routes/{incidents.py, students.py, alerts.py}`, `services/records/incidents.py`
- Modify: `services/records/models.py`
- Test: `services/records/tests/{test_incidents.py, test_students.py, test_alerts.py}`

**Interfaces:**
- **New tables:**
  - `incidents(id, created_by, created_at, current_version)`
  - `incident_versions(incident_id, version, occurred_at, type, description, red_flag bool, red_flag_terms json, edited_by, created_at)`, PK on (incident_id, version)
  - `participants(incident_id, incident_version, student_id, inferred_role null)`
  - `assessments(id, incident_id, incident_version, student_id, status, dimensions json null, level null, escalate null, suggested_emotion null, skill_version null, model null, created_at, updated_at)`, unique on (incident_id, incident_version, student_id)
  - `alerts(id, staff_id, student_id null, incident_id null, kind, assessment_id null, reason, status, note null, created_at, read_at null)`
  - `access_log(id, staff_id null, on_behalf_of null, service, student_id, action, at)`
  - `outbox(id, event_type, payload json, created_at, sent_at null)`
- **Deviation from the spec's table list:** the incident is split into `incidents` and `incident_versions`, so that versions don't need a composite foreign key. Record this in the judgment log.
- `incidents.create(session, actor, body) -> IncidentOut` runs in one transaction:
  1. Write the incident and its version 1, with participants deduplicated.
  2. Write one assessment per student, with `status="pending"`.
  3. Run the red-flag check. If it matches, write one alert per active staff member with `alerts.red_flag` (`kind="red_flag"`, `reason` = the matched terms).
  4. Write an outbox row `IncidentLogged {incident_id, version, student_ids}`. Step 3 relays it to SQS.
- **HTTP:**
  - `POST /incidents` (`incident.create`), body `{occurred_at: datetime, type, student_ids: list[int] (min 1), description: str}`.
    - Returns 201 `IncidentOut {id, version, occurred_at, type, description, students:[{id,name}], red_flag, assessment_status:"pending"}`.
    - Validation:
      - `occurred_at` later than now + 5 min → 422.
      - Empty or whitespace-only description → 422.
      - An unknown student → `404 STUDENT_NOT_FOUND`, with `details.student_ids`.
  - `PUT /incidents/{id}` (`incident.edit`, or whoever created it) takes the same body.
    - **No change:** returns 200 with the current version.
    - **A change:**
      - creates version + 1 and re-runs the red-flag check,
      - marks the old version's `pending`/`pending_review` assessments `superseded`,
      - creates `pending` assessments for the new version,
      - appends " (incident edited)" to the `reason` of every alert for this incident,
      - writes an outbox row.
    - Unknown incident → 404.
  - `GET /students?q=&class_name=` (`student.view`) → `[{id, name, class_name, level}]`.
  - `GET /students/{id}/file` (`student.view`) → `{student, incidents:[{id, version, occurred_at, type, description, red_flag, my_role:null}] (newest first), assessments:[], alerts:[]}`. Every call writes an `access_log` row with `action="view_file"`.
  - `GET /alerts?status=open` → the caller's own alerts, newest first. Needs `alerts.receive` or `alerts.red_flag`.
  - `POST /alerts/{id}/read` → sets `read_at`. Only the alert's own `staff_id` may do this; anyone else → 403.
  - `POST /alerts/{id}/close` (`assessment.review`), body `{note: str (min 1)}`, only for `kind="red_flag"` → `status="closed"`. A closed red flag is closed for every recipient: close all `red_flag` alerts of the same incident and version.

- [ ] **Step 1: Write the failing tests:**
  - `test_create_incident_lands_on_each_profile`: 2 students → each file lists the incident; 2 `pending` assessments; 1 outbox row.
  - `test_duplicate_student_saved_once`: `student_ids=[3,3]` → one participant and one assessment.
  - `test_future_date_422` and `test_blank_description_422`.
  - `test_unknown_student_404`.
  - `test_red_flag_alerts_right_staff`: the description contains "רוצה למות" → one alert for each staff member holding `alerts.red_flag`, and none for the coordinator.
  - `test_type_self_harm_flags`.
  - `test_no_permission_403`: the system admin (מנהל מערכת) posts an incident → 403.
  - `test_edit_creates_version_and_supersedes`: edit the text → version 2, the v1 assessments `superseded`, new `pending` ones, 2 outbox rows in total.
  - `test_edit_no_change_keeps_version`.
  - `test_edit_by_other_without_permission_403`: the coordinator edits the counselor's incident → 403.
  - `test_view_file_writes_access_log`.
  - `test_close_red_flag_needs_note_and_permission`: an empty note → 422; the coordinator → 403; the counselor with a note → all red-flag alerts of that incident are `closed`.
  - `test_read_other_staff_alert_403`.
  - Remove the xfail from Task 1's test.
- [ ] **Step 2:** Run `uv run pytest -q`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `uv run pytest -q`. Expected: pass.
- [ ] **Step 5:** Commit `feat(records): incidents, profiles, red-flag alerts, access log`.

### Task 4: Frontend: login, log incident, student file, alerts

**Files:**
- Create: `services/frontend/` (`create-next-app`, TypeScript, App Router)
- Create: `src/lib/records.ts`, `src/lib/session.ts`, `src/app/login/page.tsx`, `src/app/incidents/new/page.tsx`, `src/app/students/page.tsx`, `src/app/students/[id]/page.tsx`, `src/app/alerts/page.tsx`, `src/middleware.ts`

**Interfaces:**
- **Env:** `RECORDS_URL`, `RECORDS_SERVICE_TOKEN`, `SESSION_SECRET` (≥ 32 chars). The server refuses to start if one is missing.
- **`session.ts`:** an HMAC-SHA256-signed, httpOnly, `SameSite=Lax` cookie `ogen_session` holding `{staff_id, exp}` with an 8 h expiry. Permissions are **not** stored in it.
- **`records.ts`:** server-only. It adds `X-Service-Token` and `X-Staff-Id` to every call, parses our error body into `RecordsError {status, code, message, details}`, and uses a 5 s timeout.
- **`middleware.ts`:** with no valid session, redirects to `/login`.
- **Pages, all in Hebrew and RTL:**
  - **Log an incident:** date and time, type select (Hebrew labels for the six types), a searchable multi-select of students, and a description. On success it shows "האירוע נשמר" and links each student's file. It shows red flags as "נשלחה התראת דגל אדום".
  - **Student list:** filter by class, and show the level as "לא הוערך" when it is null.
  - **Student file:** the incidents, newest first.
  - **Alerts:** my open alerts. A "close" button with a note field appears only when the user has `assessment.review`, which the page reads from `/me`.
- **Error copy:**
  - 403: "אין לך הרשאה לפעולה הזו".
  - 422: the error next to the field it belongs to.
  - Any other error: "משהו השתבש, נסו שוב".

- [ ] **Step 1:** Build the pages.
- [ ] **Step 2:** Run `npm run lint && npm run build`. Expected: success.
- [ ] **Step 3:** Run locally. Log in as the counselor, log an incident with "רוצה למות" for two students, and expect both files to show it. Log in as the principal and expect the red-flag alert in Alerts.
- [ ] **Step 4:** Commit `feat(frontend): login, incident logging, student file, alerts`.

### Task 5: Contracts and CI

**Files:**
- Create: `scripts/export_openapi.py`, `contracts/openapi/records.json`, `.github/workflows/ci.yml`

**Interfaces:**
- `export_openapi.py records` writes `app.openapi()` with `indent=2, sort_keys=True`.
- **CI** runs on `pull_request` and on push to `main`, with three jobs:
  - **`records`:** a Postgres 16 service, `uv sync --locked`, and `uv run pytest -q` with `TEST_DATABASE_URL`.
  - **`contracts`:** re-export, then `git diff --exit-code contracts/`.
  - **`frontend`:** `npm ci && npm run lint && npm run build`, with dummy env values.

- [ ] **Step 1:** Write the script and `ci.yml`. Export the contract.
- [ ] **Step 2:** Push the branch and open a PR. Expected: all three jobs are green.
- [ ] **Step 3:** Commit `ci: tests, contracts, frontend build`.

### Task 6: EC2, database and CD

**Files:**
- Create: `.github/workflows/deploy.yml`, `deploy/records.service`, `deploy/frontend.service`, `docs/deploy.md`

**Interfaces:**
- **EC2:**
  - Ubuntu 24.04, t3.medium, us-east-1, with an Elastic IP.
  - The security group opens 80 to everyone and 22 for SSH deploys (key-only).
  - IAM instance profile `ogen-ec2` (its policy is empty for now).
  - The repo lives at `/home/ubuntu/ogen`.
- **Database:**
  - Try RDS PostgreSQL 16 (db.t4g.micro, private, reachable only from the EC2 security group), with the `vector` extension enabled now so step 2 can use it.
  - If RDS is refused in the account: install Postgres 16 and pgvector on the EC2.
  - Write down which option was used in `docs/deploy.md`.
- **systemd:**
  - `records`: uvicorn on `127.0.0.1:8001`.
  - `frontend`: `next start` on port 80 through `authbind`, or on port 3000 behind an nginx proxy. Use nginx if authbind gives trouble.
  - Env files live in `/etc/ogen/*.env` and are never committed.
- **`deploy.yml`:** on push to `main`, `appleboy/ssh-action@v1.2.5` runs these steps:
  1. `git reset --hard $GITHUB_SHA`
  2. `uv sync --locked` and the seed in records
  3. `npm ci && npm run build` in the frontend
  4. `sudo systemctl restart ogen-records ogen-frontend`
  5. `curl -fsS localhost:8001/health`

- [ ] **Step 1:** Provision the EC2 instance, the Elastic IP, the security group, the instance profile and the database. **Ask the user first, because these resources cost money.** Record their IDs in `docs/deploy.md`.
- [ ] **Step 2:** Do the first deploy by hand. Expected: `http://<EIP>/login` loads, and the demo flow from Task 4 works.
- [ ] **Step 3:** Add the repo secrets `EC2_HOST` and `EC2_SSH_KEY`, then merge. Expected: the deploy job is green and the site serves the merged commit.
- [ ] **Step 4:** Commit `cd: deploy to EC2 on merge`.
