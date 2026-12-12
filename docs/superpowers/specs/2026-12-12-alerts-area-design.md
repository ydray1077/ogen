# The alerts area belongs to the principal

Date: 2026-12-12. Status: approved approach (way A); this document awaits the user's approval.

## Why

Two systems are mixed up today. The review queue is the quiet one: the agent rates each file, and a reviewer
(usually the counselor) confirms or changes the level and decides whether to escalate. The alerts area should be
where management sees urgent cases. Today every escalation goes to everyone with "alerts.receive" (principal,
vice, counselor, coordinator), so the counselor gets an "escalate to management" alert about a case she herself
decides on, and urgent new escalations sit below old red flags.

## Decisions (the user's)

- The alerts area belongs to the principal. She decides which other staff members see it, by name.
- An escalation recommended by the agent reaches the area at once, marked as waiting for review (as today);
  the reviewer can still cancel it, which closes it in the area.
- A red flag reaches, at once, everyone in the area and the counselor. A counselor outside the area sees it at
  the top of her review queue as a red card, and closes it there.
- A level 4 escalation is shown red and sorted with the red flags by time.

## Goals / non-goals / anti-goals

- Goal: escalations and personal rules reach only the area's members. The counselor works from the queue.
- Goal: no delay on red flags for the counselor.
- Non-goal: changing who reviews assessments, the review flow, the red-flag word list or the email notice.
- Anti-goal: a red flag that reaches nobody who acts on it. An area with no members other than the owner is fine;
  an area with no owner must not silence escalations (see Owner).

## Approaches

- A (picked): per-person membership managed by the principal. A new permission "alerts.manage" (label "ניהול
  אזור ההתראות") marks the owner; the admin gives it to the principal role in the roles editor. The owner adds
  and removes members by name on a new tab of the alerts page.
- B: the principal edits the alert permissions per role. Coarser (two counselors cannot differ) and splits the
  roles editor between admin and principal.
- Rejected: finding the principal by the role name "מנהלת". Renaming the role would orphan the area.

## The design

Records service
- permissions: add "alerts.manage"; remove "alerts.receive" (the migration's existing "drop unknown permissions"
  step deletes its rows). Keep "alerts.red_flag", now meaning "gets red flags in the review queue".
- New table alert_members(staff_id PK → staff, added_by → staff, created_at).
- Area member = active staff who holds "alerts.manage" or has a row in alert_members. While no active staff holds
  "alerts.manage", holders of "assessment.review" are members too (in addition to alert_members), so nothing is
  silenced; one function decides membership everywhere (recipients, route guards, /auth/me). When an owner is
  assigned again, nothing is closed retroactively. (builder's call)
- Recipients: escalations (agent and reviewer) and personal-rule alerts → area members. Red flags → area members
  ∪ active holders of "alerts.red_flag". One alert row per person, as today.
- GET /alerts: allowed for area members and for holders of "alerts.red_flag"; returns the caller's own rows.
  AlertOut gains `level` besides `students`. New nullable column alerts.level, set when an escalation is created:
  the agent's level for agent escalations, the reviewer's final level for reviewer escalations. (builder's call)
- Personal rules routes: area members only (was "alerts.receive").
- GET /alerts/members (owner): the members with name, role and who added them, plus the owners.
  POST /alerts/members {staff_id}, DELETE /alerts/members/{staff_id} (owner only). Adding a member copies to them
  the open escalation and red-flag alerts of the area (one row each, deduplicated by incident/assessment), so they
  see the current picture. Removing a member closes their open escalation and rule alerts ("הוסר מאזור
  ההתראות"); red flags they hold stay. Personal rules of a non-member are kept but do not fire. (builder's calls)
- Closing a red flag still needs "assessment.review"; a member without it sees who can close it (as today).
- /auth/me (or the session) exposes `alerts_member: bool` so the frontend can choose where red flags appear.
- Owner missing: see Area member; the alerts page then tells the reader that no one owns the area.
- Seed: the principal role gets "alerts.manage" (new permission, so the seed adds it); vice and counselor roles
  do not. Demo migration, once: open escalation and rule alerts of non-members are closed with the note
  "הועבר לאזור ההתראות של ההנהלה"; "alerts.red_flag" is removed from roles without "assessment.review" (the
  vice), since they have no queue to see red flags in. In the demo, the principal adds the vice as a member (the
  user's call, see the open question), so the area shows two people.

Frontend
- Nav "התראות" and the home alerts card: area members only. The queue counter adds the open red flags of a
  non-member.
- Alerts page: tab "מי רואה את ההתראות" for the owner (list, add from a staff dropdown, remove with confirm).
  "כללי ההתראה שלי" for members.
- Sorting: urgent first (red flags and level 4 escalations) by time, newest first; then the rest by time.
  A level 4 escalation card is red with its badge.
- Review queue for a non-member with red flags: red cards at the top, same content as the alert card (reason,
  student links, close with a note).
- Permission labels: "alerts.manage" → "ניהול אזור ההתראות" with help "רואה את כל ההתראות ומחליט מי עוד
  מצוות בית הספר רואה אותן."; "alerts.red_flag" help becomes "מקבל דגלים אדומים מיד, בראש תור הבדיקה."

## Left to the builder

Names of components and endpoints, the exact copy of empty states, test layout, the contract re-export.
