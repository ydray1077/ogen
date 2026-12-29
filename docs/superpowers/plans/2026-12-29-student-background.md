# Student Background Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One editable background text per student, read first by the risk assessment and the action plan.

**Architecture:** records owns a `student_backgrounds` row per student with a version number for safe concurrent edits,
and returns it in the student file. The agent anonymizes it in one pass with the entries and sends it in its own fence.

**Tech Stack:** FastAPI, SQLAlchemy, PostgreSQL; LangGraph; Next.js server actions, `node --test`.

**Spec:** docs/superpowers/specs/2026-12-29-student-background-design.md

## Global Constraints
- Up to 5,000 characters. Hebrew, RTL, neutral gender wording.
- No background: prompts byte-identical to before.
- The contract file is exported, never edited by hand.

## Review Focus
- Two people save at once, also for the first text: the second gets 409, nothing is lost.
- A background line that imitates a log entry, or contains `</file>`: stays inside its own fence.
- A name that appears only in the background: replaced, and restored in the quotes.
- Severity quoted from the background: scored 0.
- Line breaks sent as CRLF by the browser: 5,000 typed characters are still accepted.

### Task 1: records
**Files:** `permissions.py`, `models.py` (`StudentBackground`), `routes/students.py`, `seed.py`; `tests/test_background.py`
**Produces:** `PUT /students/{id}/background {text, version}` → `{text, version, updated_at, updated_by_name}`; 409
`BACKGROUND_CHANGED` with the saved one in `details`; the file gains `background` (null when never written).
- [ ] Failing tests, then the code; full suite; export the contract; commit.

### Task 2: agent
**Files:** `anonymize.py` (`anonymize_file(...) -> (background, entries, aliases)`), `risk_graph.py`, `risk_math.py`
(`check_quotes(dims, text, background="")`), `plan_graph.py`, `skills/background-risk.md`, `skills/background-plan.md`; tests
- [ ] Failing tests, then the code; full suite; commit.

### Task 3: frontend
**Files:** `lib/background.ts`, `lib/labels.ts`, `lib/records.ts`, `app/students/[id]/{Background.tsx,actions.ts,page.tsx}`
- [ ] Failing tests, then the code; lint, types, tests, build; commit.

### Task 4: try it in Docker in a browser, with a real assessment; update `docs/spec.md`.
