# Add Student Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Staff with `students.manage` add a student (full name, class) from a pop-up on the students page.

**Architecture:** `POST /students` in records validates, normalizes and refuses duplicates under an advisory lock. The
frontend calls it from a server action behind a native `<dialog>`.

**Tech Stack:** FastAPI, SQLAlchemy, PostgreSQL; Next.js server actions, `node --test`.

**Spec:** docs/superpowers/specs/2026-12-29-add-student-design.md

## Global Constraints
- Hebrew, RTL, logical CSS properties only. Neutral wording: gender is unknown.
- The contract file is exported, never edited by hand.

## Review Focus
- Two people save the same student at once: one is created.
- "ז'1" and "ז 1" land in class "ז1".
- One word as a full name: refused, with the reason next to the field.
- A deploy after the demo students are deleted: none come back.
- A failed save: the typed text is still there.

### Task 1: records
**Files:** `permissions.py`, `routes/students.py`, `seed.py`; tests `test_add_student.py`, `test_seed.py`, `conftest.py`
**Produces:** `POST /students {name, class_name}` → 201 `StudentOut`; 409 `STUDENT_EXISTS` with `details.student_id`;
`seed.run(session, students=False)`.
- [ ] Failing tests, then the endpoint, the permission and the seed flag; full suite; export the contract; commit.

### Task 2: frontend
**Files:** `lib/students.ts` (`studentProblems(name, className) -> {name?, className?}`), `lib/labels.ts`,
`app/students/actions.ts` (`addStudent`), `app/students/AddStudent.tsx`, `StudentList.tsx`, `page.tsx`, `globals.css`
- [ ] Failing tests for `studentProblems` and the permission label, then the code; lint, types, tests, build; commit.

### Task 3: check in a browser against the real records service and PostgreSQL, then docs and the pull request.
