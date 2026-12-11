# School regulations Implementation Plan

> **For agentic workers:** executed inline (superpowers:executing-plans), user approved "build it".

**Goal:** optional school regulations (PDF/MD/DOCX/image) that complement circular-based plans; circulars prevail; conflicts quoted under the steps.

**Architecture:** knowledge owns extraction, sections and embeddings (collection `regulations`, one metadata row with mode `full`/`search`); records proxies upload/view/delete behind staff auth; the agent adds a regulations block only when they exist; frontend adds `/school` and plan sections.

**Spec:** docs/superpowers/specs/2026-12-11-school-regulations-design.md

## Global Constraints
- No regulations → prompts byte-identical to today; plan shape unchanged except `school_conflicts: []`.
- Mode threshold: 12,000 characters of extracted text (`full` ≤ 12,000 < `search`).
- Max file 10 MB. `.doc` → 415 `DOC_NOT_SUPPORTED` with Hebrew hint to save as DOCX.
- Upload/delete: permission `roles.manage`. View: `student.view`.
- Circular lines never replaced by regulation lines; a `school` line citing a section that is in a conflict is dropped.

## Review Focus
1. Regulations deleted between plans → next plan has no school block (no stale sections).
2. Scanned PDF / image with no readable text → 422 `NO_TEXT`, nothing replaced.
3. Model cites a circular id as a school line (or a regulation id as must) → dropped.
4. Conflict with ids not given to the model → dropped.
5. Plans saved before this change (no `school_conflicts`) still render.

---

### Task 1: Knowledge — extraction, storage, API
**Files:** create `knowledge/regulations.py`, `knowledge/tests/test_regulations.py`; modify `models.py` (RegulationMeta), `main.py`, `pyproject.toml` (pypdfium2, python-docx).
**Produces:** `extract(name: str, data: bytes, reader) -> str`; `mode_for(text) -> "full"|"search"`; `store(session, name, text, embedder) -> dict`; HTTP `PUT /regulations {filename, content_b64}`, `GET /regulations?sections=1`, `DELETE /regulations`; `SearchIn.collection` accepts `"regulations"` (no types needed). Sections are CircularRow number `school-regulations`, collection `regulations`, title "תקנון בית הספר", tags `["general"]`, split by `corpus.split(text, 900)`.
- Tests: md/docx/pdf extraction; image and textless PDF page go to the reader; `.doc` rejected; mode boundary 12,000/12,001; PUT replaces previous sections; DELETE removes; GET 404 `NO_REGULATIONS` when none; search with collection regulations returns only regulation hits.

### Task 2: Records — proxy routes and plan conflicts
**Files:** create `records/routes/school.py`, `records/knowledge.py` (client), tests; modify `config.py` (`knowledge_url`, `knowledge_token`), `routes/plans.py` (kind `school`, collection `regulations`, `SchoolConflict`, `school_conflicts`), `models.py` + migrations (plans.school_conflicts JSON default []), `main.py`.
- Tests: upload needs roles.manage (403 otherwise); view needs student.view; knowledge errors pass through (status/code); plan with school line + conflict saves and returns; old plan rows return `school_conflicts: []`.

### Task 3: Agent — regulations in prompts, verify
**Files:** `agent/clients.py` (`regulations()`), `agent/plan_graph.py`, `agent/verify.py` (`check_school`, `check_conflicts`), `agent/skills/plan-school.md` (new), tests.
- retrieve: `regs = knowledge.regulations()`; full → all sections; search → per-concern search K_REG=4.
- duties: when regs, human prompt gets `plan-school.md` + sources block; parse `school_lines` and `school_conflicts`.
- recommend: when regs, a third sources block; pool includes them.
- verify: school lines must cite given regulation ids; conflicts need given regulation + circular ids; drop school lines in a conflict; attach quotes/highlights.
- Tests: no regs → duties/recommend human messages equal to today's; school lines kept/dropped by the rules; conflicts attached with quotes; edit step polishes school lines too.

### Task 4: Frontend — `/school` page and plan view
**Files:** `src/app/school/{page.tsx,UploadForm.tsx,actions.ts}`, `Nav.tsx` link, `PlanSection.tsx`, `SourceButton.tsx` label, `src/lib/plan.ts` (`schoolSteps`), `records.ts` types, `next.config.ts` (serverActions bodySizeLimit 12mb), tests.
- Page: current file (name, date, mode label, char count, extracted text in `<details>`), upload/replace form, delete button with confirm; empty state explains it is optional.
- Plan: `צעדים לפי תקנון בית הספר (N)` after circular steps; conflict box at the bottom with both quotes.

### Task 5: Demo data, deploy, real check
- `records/demo_regulations.md` synthetic, with one rule conflicting a circular (e.g. parents informed only by end of week vs circular same day).
- nginx `client_max_body_size 12m`; env: records `KNOWLEDGE_URL`, `KNOWLEDGE_TOKEN`; knowledge `SERVICE_TOKENS` += `records:<secret>`.
- Deploy branch, upload demo regs, run a real plan, check school steps and conflict box; delete regs and confirm the plan is back to normal.
