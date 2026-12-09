# Ogen Step 4: Editors — alert rules, emotion dial, roles — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans.

**Goal:** Staff manage their own alert rules, confirm or change a student's emotion dial, which steers the "recommended" part of plans, and the system admin edits roles and permissions and assigns staff to roles.

**Spec:** `docs/spec.md` §2 build order step 4, FR7, FR8, §6 "Emotion dial", NFR2.

## Global Constraints
- **Permissions, from the fixed list:** `alerts.receive` for your own rules, `emotion.set` for the dial, `roles.manage` for roles and staff. Every endpoint checks one of them.
- **Dial states:** `anger`, `fear`, `sadness`, `shame`, `unclear`, with intensity 1–3. The dial changes only the "recommended" lines of a plan, never the risk level.
- **The system can never lock itself out:** no change may leave zero active staff holding `roles.manage` (`409 LAST_ADMIN`).
- **A deploy never undoes the admin's edits:** the seed adds to the demo roles only permissions that are new to the product.

## Review Focus
1. **Removing `roles.manage` from the last role that has it, or moving the last admin to another role** → 409. Test in T2.
2. **Deleting a role that still has staff** → `409 ROLE_IN_USE`. Test in T2.
3. **A dial set and then the agent suggests another state:** the confirmed dial stays; the suggestion is shown beside it. Test in T1.
4. **The seed runs after the admin removed a permission from a demo role:** the permission stays removed. Test in T2.
5. **A plan built with no confirmed dial:** "לא ברור". **With a dial:** its state reaches the prompt and nothing else. Test in T3.

### T1 records — emotion dial
- **Table:** `emotion_states(id, student_id, state, intensity, source ('staff'), set_by, set_at)`, one row per change.
- **`POST /students/{id}/emotion`** (`emotion.set`), body `{state, intensity}`.
- **The file** gains `emotion: {state, intensity, set_by_name, set_at} | null` (the latest staff row) and `suggested_emotion` (from the latest assessment that has one).
- **Tests:** set → shown; it needs `emotion.set`; validation; a later suggestion does not change the confirmed dial.

### T2 records — roles and staff
- **Endpoints, all `roles.manage`:**
  - `GET /roles` → `[{id, name, permissions, staff_count}]`
  - `POST /roles {name}`
  - `PUT /roles/{id}/permissions {permissions: [...]}`, values from `permissions.ALL` only
  - `DELETE /roles/{id}`
  - `GET /staff` → `[{id, name, email, role_id, active}]`
  - `PUT /staff/{id}/role {role_id}`
- **Guards:** `LAST_ADMIN` (409), `ROLE_IN_USE` (409), a duplicate name → 409.
- **Seed:** the table `app_meta(key PK, value json)` keeps `known_permissions`. The seed adds to demo roles only the permissions in `ALL - known`, then stores `ALL`.
- **Tests:** one per bullet, plus Review Focus 1, 2 and 4.

### T3 agent — the dial steers plans
- **`plan_graph`** reads `file.emotion`. The prompt line "מצב רגשי שאושר: <label, intensity>", or "לא ברור" when there is none, and the map in `emotion-approaches.md` decide the "recommended" lines.
- **Tests:** no dial → "לא ברור" in the prompt; a dial → its Hebrew label in the prompt; names are still never sent.

### T4 frontend
- **"הגדרות התראה" page** (`/settings/alerts`, `alerts.receive`): list your rules in Hebrew, add a rule (type / count / level form), delete a rule.
- **On the student page:** an emotion-dial card. It shows the confirmed state, the AI suggestion, and for `emotion.set` holders a form (5 states, intensity 1–3).
- **"ניהול תפקידים" page** (`/admin/roles`, `roles.manage`):
  - a role × permission checkbox table with Hebrew permission labels, saved per role,
  - add a role, delete an empty role,
  - a staff list with a role select.
- **Nav** links by permission.
