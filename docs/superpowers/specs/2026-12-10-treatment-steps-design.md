# Treatment steps log: design

## Why
Staff need to record how they handled each entry. When the agent builds an updated plan, it must still see the whole history (suicide, violence and sexual matters included). But it must tell apart a past entry that was handled from one that was not, so it does not reissue immediate "must" steps for something already being handled.

## Goals
- **Steps column.** A "צעדים שננקטו" column in the "אירועים ושיחות" table on the student file.
- **Log.** Each entry has a log of steps: free text, the date the step was taken, and who wrote it.
- **Adding and editing.** Staff can add steps at any time and edit past steps.
- **Plan agent.** The plan agent reads the log as it is now. Past entries with steps count as handled: no new immediate duties for them, but they stay in the history, and in the reasoning for the current event.

## Non-goals
- **History of edits.** No edit history is kept. The agent reads the current log, and keeping it accurate is the staff's job, as the user decided.
- **Risk assessment.** Steps do not change risk assessment or levels (my call: the plan only, for now).
- **Reassessment.** Steps do not trigger a new assessment.

## Anti-goals
- **Forgetting the past.** The agent must not drop or ignore a past entry because it has steps. A handled suicide remark still informs the plan for a new fight.

## Approach
The user chose a log with editing (a mix of the two options offered). The other option, one editable text per entry, loses who did what and when.

## Design
**records**
- **Table.** New table `treatment_steps`: id, incident_id, student_id, text (1–2000), taken_on (date, defaults to today), created_by, created_at, updated_by, updated_at.
- **Per student (my call).** Steps belong to the entry *for one student*, because an entry can involve several students, and handling one of them does not mean the others were handled.
- **Permission.** New permission `steps.record`, seeded to all four roles and editable on the roles screen.
- **Endpoints.**
  - `POST /incidents/{id}/students/{sid}/steps` with `steps.record`. The student must be on that entry.
  - `PUT /steps/{id}`: the author, or anyone with `incident.edit`. Stores updated_by and updated_at.
  - No delete (my call). A wrong step is corrected by editing it.
- **In the file.** `GET /students/{id}/file` returns `steps` on each entry, as a list ordered by taken_on: id, text, taken_on, author name, updated.
- **Access log.** Writing a step is logged, like other writes.

**agent (plan only)**
- **Anonymize.** Step text is anonymized like descriptions, since staff names appear in it.
- **File text.** The file text for the plan adds under each entry `צעדים שננקטו: <date> <text>; …` or `צעדים שננקטו: אין`. The risk graph's file text is unchanged.
- **analyze.** Each concern gets `handled: true|false`. It is true when every entry behind that concern has steps, and it is decided by the model from the log.
- **duties.** No immediate "must" lines for a handled concern that is not part of the latest entry. "must not" lines and duties for the latest entry are unaffected.
- **recommend.** It may build on past handling, for example a follow-up, or a pattern repeating despite handling.
- **Evals.** Two new cases.
  - **r06:** a past sexual remark *with* steps, plus a new fight. "must" does not cite the sexual-harm circular.
  - **r07:** the same *without* steps. "must" does cite it.
  - **Checker.** The checker gains `must_not_cite`.

**frontend**
- **Column.** A fourth column, "צעדים שננקטו", lists each step as `date · name: text`, with an "עריכה" button when allowed.
- **Adding a step.** "הוספת צעד" opens a small form with text and a date (default today).
- **Who sees the buttons.** The buttons show only with `steps.record` (add) or the edit rule.

## Left to the builder
- Layout details of the column.
- The exact prompt wording.
