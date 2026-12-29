# Adding students from the students page

Status: approved by the user in conversation, 2026-12-29, with their correction: a button and a pop-up, not a page;
full name and class only.

**Why:** students exist only as seed data. The demo students are about to be deleted, and without a way to add
students nobody can log an entry or build a plan.

**What the user sees**
- A button "הוספת תלמיד" at the top of the students page. An empty school also shows it in the middle of the page.
- It opens a pop-up with two fields: full name, and class (existing classes are suggested, a new one can be typed).
- After saving, the pop-up stays open: it says who was saved, links to the file, clears the name and keeps the class.
- A problem is explained next to its field and nothing typed is lost. The same name in the same class is refused,
  with a link to the existing student.

**Rules**
- New permission `students.manage` ("הוספת תלמידים"): principal, vice principal, counselor, admin. Not the coordinator.
- A full name has at least two words, up to 120 characters; a class has 1 to 20. Extra spaces are removed, and "ז'1" and "ז 1" are
  saved as "ז1", so one class does not become two.
- Gender is not asked. It stays `other`, shown as "לא צוין", and texts use the neutral form.
- `seed.py` no longer adds the 24 demo students unless asked (`--students`), so a deploy cannot bring them back. It also
  no longer guesses the gender of existing students from their first names: that was for demo data, and would be wrong for real ones.

**Not included:** editing or removing a student, importing a list.

**Approaches:** (1) pop-up on the students page: chosen by the user, the list stays in view. (2) A separate page: more
room, one more screen. (3) Reuse `school.manage` instead of a new permission: less work, but silently widens what its
holders may do.
