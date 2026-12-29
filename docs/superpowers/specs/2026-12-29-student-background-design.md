# Personal background in the student's file

Status: approved by the user in conversation, 2026-12-29, with their addition: the action plan reads it too.

**Why:** staff know things about a student that no single entry says: a divorce, a loss, a diagnosis, what helps. The
assessment and the plan should judge what happened knowing what is behind it.

**What the user sees**
- "רקע אישי", a card near the top of the file, above "למה סומן": the text, who last updated it and when, and "עריכה".
- Editing opens a large text box with example text and a hint: something that happened, or any sign of danger, is logged
  as an entry; family members' names are left out.
- If someone else saved meanwhile, nothing is overwritten: the typed text stays, the saved text is shown under it, and
  saving again is a deliberate choice.

**Rules**
- One shared text per student, up to 5,000 characters. It can be emptied. Older versions are not kept; edits are logged.
- New permission `student.background` ("עריכת רקע אישי"): principal, vice principal, counselor, coordinator. Everyone with
  `student.view` reads it.
- Saving starts nothing: no assessment, no alert, no red-flag check. The next assessment or plan reads it.
- Names and classes are replaced like in the rest of the file. Relatives' names are not known to the app, hence the hint.
- **Assessment:** the model reads it before the entries. It may support `red_flag_signs` and `protective_factors`.
  `severity` and `role` rest on entries only, and code enforces that. It never changes `frequency` or `trend`.
- **Action plan:** every step that reads the student's history reads the background, before the entries. It shapes the
  summary and the recommendation; duties still answer logged entries. A file with no entries still has nothing to plan.
- Without a background, the prompts are byte-identical to today's.

**Not included:** history of versions, attachments, notes per staff member.

**Approaches:** (1) one shared text with a version number: chosen; one place to read, safe when two people edit. (2) A
list of dated notes: keeps history, but nobody maintains a summary and it repeats the log. (3) A new entry kind in the
log: would trigger assessments and sit in time order, which background does not have.
