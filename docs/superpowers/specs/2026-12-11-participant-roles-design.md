# Participant roles on incidents — design

## Why
The incident form saves only a list of students. Nobody records who hurt whom. The plan agent reads only the
description, so "קילל את נועם פרץ" (written from Alon's side) reached Noam's plan as "קילל את תלמיד א'" with no
subject, and the plan treated Noam as the one who cursed. The risk agent guesses a role per student
(`participants.inferred_role`), but the guess is often impossible from the text and the plan agent never reads it.

## Goal
Every student on an incident carries a role the staff confirmed: פוגע, נפגע, עד or מעורב. The agent
suggests the roles while the staff write the entry; the staff keep or change them before saving. Both agents
read the confirmed roles instead of guessing.

## Non-goals
- No role on routine sessions (kind `session`): the row stores null and the form hides the picker.
- No automatic rewriting of existing incidents. They show "לא סומן" until someone edits them.
- No role-based permissions (a target's file is visible exactly as today).

## Anti-goals
- The agent's suggestion is never saved without the staff seeing it in the form.
- A role never reaches the model next to a real name: roles go through the same anonymizer as the text.

## Approaches considered
- **A. Staff pick, agent suggests (chosen by the user; every student must get a role).** A role picker per student; the agent pre-fills it from the
  description; staff confirm. Costs one Haiku call per suggestion and one new agent endpoint.
- **B. Staff pick only.** Same picker, default מעורב, no suggestion. Cheaper, one more manual step per incident.
- **C. Agent guesses only (today).** Rejected: the text often does not say who acted.

## Design

### Data (records)
- `participants.role` — new nullable `String(20)`, values `initiator | target | witness | involved`. Set by staff.
  Labels: initiator "פוגע/ת", target "נפגע/ת", witness "עד/ה", involved "מעורב/ת".
- `IncidentIn.roles: dict[int, Role] = {}` keyed by student id. **For an incident every student must have a role**
  (user's decision): a missing one → 422 `ROLE_MISSING` with the missing ids. Ignored for a session (stored null).
  A key for a student not in `student_ids` → 422 `ROLE_STUDENT_NOT_LISTED`.
- An edit writes a new version, so roles are per version like the student list. An edit that only changes roles
  is a real change (the "same as before" check includes roles).
- Migration: `ALTER TABLE participants ADD COLUMN IF NOT EXISTS role varchar(20)`. Old rows stay null.
- `participants.inferred_role` stays in the table but is no longer written or read (dropping it is out of scope).

### File API (records)
- `FileIncident.my_role` now comes from `participants.role` (null → not marked).
- New `FileIncident.participants: list[{student_id, name, role}]` — everyone on that version, so the agent can
  say who did what.

### Suggestion (agent)
- `POST /roles/suggest`, body `{description, kind, students: [{id, name, gender}]}` → `{roles: {id: role}}`.
  Agent service token like `/plans`.
- Names are replaced with aliases before the model call (same anonymizer rules), and the answer is mapped back
  to ids. Model: Haiku. Traced in Langfuse. Short prompt in `skills/roles-suggest.md`.
- Answer validated: unknown ids or roles dropped; missing ids left out. Timeout or model error →
  `{roles: {}}` with 200, so the form simply keeps what it has.
- Skipped (no call) when there is one student or the description is under 10 characters.

### Form (frontend)
- Under each picked student a required select with the four roles, starting empty ("בחירת תפקיד"). Hidden
  for sessions. Save is blocked while any select is empty, with the message "יש לבחור תפקיד לכל תלמיד"
  (user's decision: every side gets a role; the agent's suggestion is optional help).
- When the description field loses focus, or a student is added, and there are 2+ students, the form asks the
  agent for a suggestion and fills only the selects the user has not touched. A suggested value counts as chosen,
  and the line "התפקידים הוצעו אוטומטית — כדאי לבדוק" shows while any suggested value is untouched.
- The edit form shows the saved roles; an old incident with null roles opens with empty selects, so saving an
  edit requires choosing them.
- Student file: the incident row shows the student's role ("פוגע/ת", "נפגע/ת"…), or nothing when null.

### Agents
- Anonymizer: under every incident line, `  מעורבים: תלמיד א' (נפגע/ת), תלמיד ב' (פוגע/ת)`, built from
  `participants` before the name replacement (so it is anonymized like the rest). Null role → "לא סומן".
  Used by both the plan and the risk graph.
- Risk rubric: `inferred_role` is removed from the model's output. The "role" dimension reads the staff role
  from the text.
- Plan prompts (`plan-analyze.md`): the roles line is authoritative; when the description and the roles
  disagree, trust the roles; a target gets support duties, not discipline.

## Calls made after the builder check (mine, correctable)
- **Old incidents and risk scoring:** `risk_math` counts a witness apart from the involved. Old rows have no staff
  role, so the file API also returns the legacy guess as `FileIncident.inferred_role` (read-only), and `risk_math`
  uses `my_role or inferred_role`. The screen still shows "לא סומן" for old rows. No backfill.
- **Who calls `/roles/suggest`:** a server action in the frontend, with the agent token, like `/plans`. It sends
  the picked ids; the action looks up names and genders from the student list it already loaded. The agent does
  no permission check (it saves nothing); the action requires a logged-in user who may file incidents.
- **Roles-only edit:** behaves like any other edit today (new version, new pending assessments). Plans are still
  built by hand.
- **Rollout:** `ResultIn` ignores an `inferred_role` it still receives, so the two services can deploy in any
  order. Tests, goldens and eval fixtures are updated to carry `participants`.
- **Sessions:** `roles` sent for a session are ignored (stored null). The anonymizer prints no roles line for a
  session.

## Left to the builder
- Exact UI layout of the role select.
- Prompt wording, within the rules above.

## Acceptance
- The Alon/Noam incident, edited to Alon = פוגע, Noam = נפגע: Noam's new plan has no discipline line for cursing
  and does have support for a hurt student; Alon's plan treats him as the one who cursed.
- An eval case for this (`eval/recommend_cases.yaml`), checked with the real model.
