# Ogen Step 2: Knowledge (RAG) + Action Plan — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A staff member presses "Build plan" on a student. They get must / must not / recommended lines, and each line shows the verbatim circular paragraph with its circular number, title and section. Every LLM call is traced in Langfuse.

**Architecture:** Two new FastAPI services.
- **`knowledge`:**
  - owns the `knowledge` database (pgvector),
  - has a CLI ingester that reads the circular folders, splits them into paragraph chunks, tags each chunk with Claude Haiku and embeds it with Cohere,
  - exposes `POST /search`.
- **`agent`:** runs a LangGraph graph:
  1. load the file from records (as a tool),
  2. anonymize it,
  3. search knowledge (as a tool),
  4. one Claude Sonnet call that returns chunk ids, not text,
  5. a code check and quote attach,
  6. save the plan to records.

records gains plan storage. The frontend gains the button and the plan view.

**Tech Stack:** Python 3.12, uv, FastAPI, SQLAlchemy 2, psycopg 3, pgvector (`pgvector` python package), boto3 (Bedrock runtime), LangGraph + `langchain-aws` (`ChatBedrockConverse`), `langfuse` (LangChain callback), httpx, respx, pytest · Next.js 16.

**Spec:** `docs/spec.md` (feedback version, cc3659f), sections §3 "Action plan", §6 "Action plan" and "Circulars", FR6, NFR1b, and the citation rows of the test plan.

## Global Constraints

- **Errors:** always `{"error": {"code", "message", "details"}}`.
- **Models (Bedrock, us-east-1), verbatim:**
  - plans: `us.anthropic.claude-sonnet-5-5`
  - tagging: `us.anthropic.claude-haiku-5-5`
  - embeddings: `cohere.embed-multilingual-v3` (1024 dims, `input_type` `search_document` for chunks and `search_query` for queries, `truncate: "END"`)
- **Timeouts:** Bedrock 60 s; between services 5 s; 1 retry.
- **The model never sees names or classes (NFR1b).** Students become "תלמיד א'", "תלמיד ב'" in order of first appearance. The student whose plan is built is always "תלמיד א'".
- **The plan's quoted text always comes from knowledge, never from the model.** The model returns `chunk_id`s only.
- **A plan line survives only if** its chunk was among the retrieved chunks **and** the chunk's tags intersect the file's incident types, or include `general`.
- **Incident-type tags**, verbatim from records: `violence`, `harassment`, `threat`, `verbal_abuse`, `self_harm_concern`, `other`, plus `general`.
- **The circulars text is not committed.** It is public, but copied from a government site, so it lives outside the repo and is synced to the server under `/srv/ogen/circulars`.
- **Tests never call Bedrock or Langfuse.** Bedrock is injected as a client object; tests pass fakes.
- **Synthetic data only.**

## Review Focus

1. **A file whose incident types match no chunk at all** (only `other`, with every `general` chunk filtered out by a narrow search) → a plan with zero lines and "לא נמצא חוזר עבור: …", not a 500. Test in Task 4.
2. **The model returns an unknown `chunk_id`, a duplicate id, a `kind` outside the three, or invalid JSON** → unknown and duplicate ids are dropped and counted, a bad `kind` is dropped, invalid JSON gets one retry and then `502 AI_UNAVAILABLE`. Test in Task 4.
3. **A section longer than the chunk limit with no blank lines** → split at sentence ends. Every chunk's `text` stays an exact substring of the section file. Test in Task 1.
4. **A student with no incidents** → `409 NOTHING_TO_PLAN` before any model call. Test in Task 4.
5. **Running the ingester twice, or two folders with the same circular number** (the corpus has 519 twice) → each circular is stored once, and a re-run replaces its chunks without duplicating them. Test in Task 2.

---

### Task 1: knowledge — corpus reader and chunker (pure)

**Files:**
- Create: `services/knowledge/{pyproject.toml, corpus.py, README.md}`
- Test: `services/knowledge/tests/{test_corpus.py, fixtures/}`. Two tiny **invented** circular folders in the same format (`manifest.json` + section files, one of them with a `_OCR_` file), not copied from the Ministry.

**Interfaces:**
- `corpus.Circular`, a dataclass with these fields:
  - `number: str` — from the folder name `NN_<number>_...`, e.g. `"418"`, or for old-style circulars the manifest `title` up to the first space after the numbering (`"תשס/2(א) 2.1-2"`)
  - `title: str`
  - `label: str`
  - `url: str`
- `corpus.Chunk`, a dataclass with these fields:
  - `circular_number: str`
  - `section: str` — e.g. `"4.1"`, or `""` for unnumbered sections such as "דבר המנכ"ל"
  - `section_title: str`
  - `ordinal: int` — the position within the circular
  - `text: str`
- `corpus.parse_toc_title(raw: str | None) -> tuple[str, str]`: `".1.1תמצית"` → `("1.1","תמצית")`; `"1.2 הנחות יסוד"` → `("1.2","הנחות יסוד")`; `".1פרק א': היערכות"` → `("1","פרק א': היערכות")`; `"דבר המנכ\"ל"` → `("", "דבר המנכ\"ל")`; `None` → `("", "")`.
- `corpus.read(root: Path) -> list[tuple[Circular, list[Chunk]]]`, with these rules:
  - **Folders without a `manifest.json` and with "דף_הבית" in the name** are skipped.
  - **Within each circular, sections are taken in manifest order**, skipping order 0 (the header), files whose name contains `_OCR_`, and sections whose text is under 40 characters once whitespace is trimmed (bare headings).
  - **A circular number seen a second time** is skipped.
- `corpus.split(text: str, limit: int = 900) -> list[str]`:
  - **Paragraphs:** blank lines separate paragraphs, and adjacent paragraphs are packed into one piece while it stays ≤ `limit`.
  - **Long paragraphs:** a paragraph over `limit` is split after `. `, `? ` or `! `.
  - **Exact text:** every piece is an exact substring of `text` once its edges are trimmed.

- [ ] **Step 1: Write the failing tests:**
  - `test_parse_toc_title_cases`: the five examples above.
  - `test_read_skips_header_ocr_short_and_duplicates`: the fixture has circular `111` twice, an OCR file and a 10-character heading → one `111`, no OCR text, no heading chunk.
  - `test_chunks_keep_section_and_order`.
  - `test_split_packs_paragraphs`: three 300-character paragraphs with `limit=700` → 2 pieces.
  - `test_split_long_paragraph_on_sentences`: one 2,000-character paragraph made of 100-character sentences → each piece ≤ 900 and each piece in `text`.
  - `test_split_never_loses_text`: joining the pieces back gives the same non-whitespace characters as the input.
- [ ] **Step 2:** Run `cd services/knowledge && uv run pytest -q tests/test_corpus.py`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the tests. Expected: PASS. Then run `uv run python -c "import corpus; from pathlib import Path; r=corpus.read(Path('/home/augmented/course/Circulars_Ogen/Circulars_Ogen')); print(len(r), sum(len(c) for _,c in r))"`. Expected: 13 circulars and roughly 700–1,500 chunks. Write the actual numbers in the ledger.
- [ ] **Step 5:** Commit `feat(knowledge): circular reader and paragraph chunker`.

### Task 2: knowledge — store, tag, embed, search

**Files:**
- Create: `services/knowledge/{config.py, db.py, models.py, errors.py, bedrock.py, tagger.py, ingest.py, main.py, .env.example}`
- Test: `services/knowledge/tests/{conftest.py, test_ingest.py, test_search.py}`

**Interfaces:**
- **Tables:**
  - `circulars(number PK, title, label, url)`
  - `chunks(id serial, circular_number FK → circulars ON DELETE CASCADE, section, section_title, ordinal, text, tags text[], embedding vector(1024))`, with an index `USING hnsw (embedding vector_cosine_ops)`.
  - Schema creation runs `CREATE EXTENSION IF NOT EXISTS vector`.
- **`bedrock.Embedder`** is a Protocol with `embed(texts: list[str], kind: Literal["document","query"]) -> list[list[float]]`.
  - `bedrock.CohereEmbedder(client)` sends batches of ≤ 96 texts.
- **`tagger.Tagger`** is a Protocol with `tags(text: str, title: str) -> list[str]`.
  - `tagger.HaikuTagger(client)` makes one Converse call with a fixed Hebrew prompt and the list of allowed tags, and keeps only allowed tags.
  - An empty result → `["general"]`.
- **`ingest.run(session, root, embedder, tagger) -> dict`** returns `{circulars, chunks}`.
  - For each circular: delete its old row (the cascade removes its chunks), insert the circular, then tag, embed and insert its chunks, committing per circular.
  - CLI: `uv run python ingest.py <root>`.
- **HTTP:**
  - `GET /health`.
  - `POST /search` `{query: str (min 1), types: list[str] (min 1), k: int = 8 (1–20)}` → `[{chunk_id, circular_number, circular_title, section, section_title, text, tags, score}]`. It filters with `tags && (:types || '{general}')` and orders by cosine distance.
  - `GET /chunks?ids=1,2` → the same shape without `score`.
  - All three need the `X-Service-Token` header (the `agent` token).
  - The search embedder comes from the app state, so tests can set a fake.

- [ ] **Step 1: Write the failing tests.**
  - **Shared fakes:** `FakeEmbedder` returns a deterministic 1024-dimensional vector that puts weight on dimensions keyed by known Hebrew words, so "אובדנות" is near the suicide chunks. `FakeTagger` maps keywords to tags.
  - `test_ingest_counts_and_tags`.
  - `test_ingest_twice_no_duplicates`.
  - `test_search_filters_by_type_and_general`: a `self_harm_concern` query never returns a chunk tagged only `violence`, and `general` chunks are allowed.
  - `test_search_ranks_by_similarity`.
  - `test_search_validation_422`.
  - `test_get_chunks_by_ids`.
  - `test_missing_service_token_401`.
- [ ] **Step 2:** Run `uv run pytest -q`. Expected: FAIL. The tests use `TEST_DATABASE_URL` pointing at the `knowledge_test` database on the local pgserver, which ships pgvector.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `uv run pytest -q`. Expected: PASS.
- [ ] **Step 5:** Commit `feat(knowledge): ingest with tags and embeddings, search`.

### Task 3: records — plan storage

**Files:**
- Modify: `services/records/models.py`, `services/records/main.py`
- Create: `services/records/routes/plans.py`
- Test: `services/records/tests/test_plans.py`

**Interfaces:**
- **Table:** `plans(id, student_id FK, version int, lines json, removed_lines int, not_found_types json, skill_version, model, created_by FK staff, created_at)`, unique on (student_id, version).
- **`POST /students/{id}/plans`** (`plan.create`), body `{lines:[{kind: "must"|"must_not"|"recommended", text, chunk_id, circular_number, circular_title, section, section_title, quote}], removed_lines:int ≥0, not_found_types: list[str], skill_version, model}`.
  - Returns 201 with `{id, version, ...}`. `version` = max + 1.
  - Writes an access_log row with `action="create_plan"`, `service` = the caller.
- **`GET /students/{id}/plans/latest`** (`student.view`) → the latest plan, or `404 PLAN_NOT_FOUND`.
- **`GET /students/{id}/file`** is unchanged. The agent reads it with the staff member's id, so the access log records `service="agent"` and that staff member.

- [ ] **Step 1: Write the failing tests:**
  - `test_create_plan_versions`: two posts → versions 1 and 2.
  - `test_create_plan_needs_permission`: the system admin (מנהל מערכת) → 403.
  - `test_bad_kind_422`.
  - `test_latest_plan`.
  - `test_latest_plan_404`.
  - `test_agent_reading_file_logs_service_agent`: send the agent token with the counselor's staff id → the access_log row has `service == "agent"`.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement. Re-export `contracts/openapi/records.json`.
- [ ] **Step 4:** Run the whole records suite. Expected: PASS.
- [ ] **Step 5:** Commit `feat(records): store action plans`.

### Task 4: agent — action-plan graph

**Files:**
- Create: `services/agent/{pyproject.toml, config.py, errors.py, clients.py, anonymize.py, verify.py, plan_graph.py, llm.py, tracing.py, main.py, README.md, .env.example}`
- Create: `services/agent/skills/{plan-prompt.md, emotion-approaches.md}`. The emotion map is a first draft, and "unclear" is used until the dial exists (step 4).
- Test: `services/agent/tests/{test_anonymize.py, test_verify.py, test_plan_graph.py, test_api.py}`

**Interfaces:**
- **Config:**
  - `RECORDS_URL`, `KNOWLEDGE_URL`
  - `RECORDS_TOKEN` (the agent's token at records), `KNOWLEDGE_TOKEN`
  - `SERVICE_TOKENS` (who may call the agent, e.g. `frontend:<secret>`)
  - `PLAN_MODEL`, default `us.anthropic.claude-sonnet-5-5`
  - `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`, all optional; when they are missing, tracing is off.
- **`anonymize.anonymize(file: dict, student_id: int) -> tuple[str, dict[str,str]]`** returns the Hebrew text that is sent to the model, plus a map from alias to name, which is kept only in memory.
  - **The text:** the incidents, newest first, each written as "<date> | <Hebrew type labels> | <description>".
  - **Replaced:** every known student name in the description (the file's own student plus the names in the records `/students` list) becomes its alias. The class name is removed.
- **`verify.check(lines: list[dict], retrieved: dict[int, dict], file_types: set[str]) -> tuple[list[dict], int]`** keeps a line only if all of these hold:
  - `kind` ∈ {must, must_not, recommended}
  - the `chunk_id` is in `retrieved`
  - the chunk's tags intersect `file_types ∪ {"general"}`
  - the chunk id is not already used by a line of the same kind

  For each kept line it attaches `quote`, `circular_number`, `circular_title`, `section` and `section_title` from `retrieved`. It returns the kept lines and the number dropped.
- **`plan_graph.build(llm, records, knowledge) -> CompiledGraph`.** The nodes run in this order:
  1. `load` — get the file and the incident types. With no incidents → `409 NOTHING_TO_PLAN`.
  2. `anonymize`
  3. `search` — query = the anonymized text clipped to 2,000 chars, `types` = the file's types, `k=8`.
  4. `write` — one LLM call. The system prompt comes from `skills/plan-prompt.md`. The model answers in JSON `{"lines":[{"kind","text","chunk_id"}]}` and sees only the chunk ids and their texts. Invalid JSON gets one retry with the parse error, then `502 AI_UNAVAILABLE`.
  5. `verify`
  6. `save` — `POST` to records `/students/{id}/plans`, with `not_found_types` = the file types that no retrieved chunk carries.
- **`llm.py`** provides `make_llm()` → `ChatBedrockConverse(model=PLAN_MODEL, temperature=0, max_tokens=2000)`.
- **`tracing.py`** provides `callbacks()` → `[langfuse CallbackHandler]`, or `[]` when the keys are missing.
- **HTTP:**
  - `POST /plans` with the headers `X-Service-Token` and `X-Staff-Id` and the body `{student_id}`.
  - It first calls records `GET /me` to confirm `plan.create` (→ 403 if missing), then runs the graph.
  - It returns the plan that records stored (201).
  - The records and knowledge errors it passes through: 404 student; 503 `KNOWLEDGE_UNAVAILABLE` or `RECORDS_UNAVAILABLE` after the retry.

- [ ] **Step 1: Write the failing tests.** Use a fake LLM (a LangChain `FakeListChatModel`, or a tiny class with `invoke`) and respx for records and knowledge.
  - `test_anonymize_replaces_names_and_class`: the output contains no student name and no class, and does contain "תלמיד א'".
  - `test_verify_drops_unknown_duplicate_badkind_and_offtype`.
  - `test_verify_attaches_verbatim_quote`: `quote == retrieved[id]["text"]`.
  - `test_graph_happy_path_saves_plan`: records receives a plan whose lines carry quotes.
  - `test_graph_no_incidents_409_no_llm_call`.
  - `test_graph_invalid_json_retries_then_502`.
  - `test_graph_no_matching_chunks_reports_not_found`.
  - `test_graph_knowledge_down_503`.
  - `test_api_forbidden_without_plan_create`.
  - `test_model_never_sees_names`: record every prompt the fake LLM receives, and assert that no seed student name appears in it. This is the NFR1b fairness guard.
- [ ] **Step 2:** Run `cd services/agent && uv run pytest -q`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the tests. Expected: PASS. Export `contracts/openapi/agent.json` and `contracts/openapi/knowledge.json`.
- [ ] **Step 5:** Commit `feat(agent): action plan graph with verified citations`.

### Task 5: frontend — build and show the plan

**Files:**
- Modify: `src/lib/config.ts` (adds `AGENT_URL` and `AGENT_SERVICE_TOKEN`, with a 90 s timeout for plans), `src/lib/records.ts` (adds the `Plan` type), `src/app/students/[id]/page.tsx`
- Create: `src/app/students/[id]/PlanSection.tsx`, `src/app/students/[id]/actions.ts`

**Interfaces:**
- **Student page:**
  - It shows the latest plan, if there is one, grouped under "חובה", "אסור" and "מומלץ".
  - Each line shows its text and, under it, a quote block: the verbatim `quote`, then "חוזר מנכ"ל <number> · <circular_title> · סעיף <section> <section_title>".
  - It shows "<n> שורות הוסרו כי לא נמצא להן מקור מתאים" when `removed_lines > 0`, and "לא נמצא חוזר עבור: <types in Hebrew>".
- **"בניית תוכנית פעולה" button:**
  - It appears only with `plan.create`.
  - It calls a server action that posts to the agent, and shows "בונה תוכנית… (עד דקה)" while waiting.
  - It shows these errors:
    - 409: "אין אירועים מתועדים לתלמיד"
    - 502 or 503: "שירות הבינה המלאכותית לא זמין כרגע, נסו שוב"
    - 403: the standard copy

- [ ] **Step 1:** Implement.
- [ ] **Step 2:** Run `npm run lint && npm test && npm run build`. Expected: green.
- [ ] **Step 3:** Commit `feat(frontend): build and show action plan`.

### Task 6: golden set, evaluation, CI

**Files:**
- Create: `services/agent/eval/golden.yaml`, `services/agent/eval/run_golden.py`, `services/agent/tests/test_golden_recorded.py`, `services/agent/tests/recordings/`
- Modify: `.github/workflows/ci.yml` (adds `knowledge` and `agent` jobs; the `knowledge` job runs a `pgvector/pgvector:pg16` service; contracts for all three services)

**Interfaces:**
- **`golden.yaml`** holds about 10 synthetic cases.
  - **Each case has:** `id`, `incidents` (types and a Hebrew description), and `expect` (a list of `{circular_number, section_prefix}`, where any one of them counts as correct).
  - **Example:** a statement of wanting to die → `418` / `4.1`. Family violence disclosed → `234`. A sexual offence against a minor → `425`. Repeated peer violence → `492` / chapter 3 (the agent drafts the full list from the corpus).
  - **The user approves the list** before it is treated as truth. Until then the file is marked `status: draft`.
- **`run_golden.py`** runs on demand, with real Bedrock and the real knowledge service. For each case it reports two things, prints a table and sends a Langfuse score per case:
  - **`hit@8`:** an expected section is among the retrieved chunks.
  - **`cited`:** the plan cites an expected section, and none of its lines was dropped as unmatched.
- **`test_golden_recorded.py`** runs in CI. It replays stored knowledge results and LLM answers for 3 cases, and checks that the verify step and the expected-section matching give the recorded verdicts.

- [ ] **Step 1:** Draft `golden.yaml` from the corpus with `status: draft`, and write the recorded test (watch it fail before the replay is wired up).
- [ ] **Step 2:** Implement the replay and the runner. The recorded test now passes.
- [ ] **Step 3:** Update CI and push. Expected: all jobs green.
- [ ] **Step 4:** Commit `test(agent): golden citation set and CI`.

### Task 7: deploy step 2

**Files:**
- Modify: `deploy/setup-server.sh` (agent and knowledge tokens, new env files), `deploy/deploy.sh` (syncs the knowledge and agent services, restarts all four), `docs/deploy.md`
- Create: `deploy/ogen-knowledge.service` (`127.0.0.1:8002`), `deploy/ogen-agent.service` (`127.0.0.1:8003`), `deploy/ingest.sh`

**Interfaces:**
- **IAM:** the role `yonathann-ogen-ec2` gets an inline policy `bedrock-invoke` with `bedrock:InvokeModel` and `bedrock:Converse*` on the three model ids and their inference profiles.
- **Corpus:** `rsync` from `/home/augmented/course/Circulars_Ogen/Circulars_Ogen/` to `/srv/ogen/circulars/`. `deploy/ingest.sh` runs the ingester on the server, using the instance role. It is run by hand once, and again whenever the circulars change.
- **Langfuse keys:** the user writes them into `/etc/ogen/agent.env` on the server. The agent never prints them.

- [ ] **Step 1:** Ask the user to approve the IAM change and to create Langfuse keys.
- [ ] **Step 2:** Deploy, sync and ingest. Expected: ingest prints the circular and chunk counts.
- [ ] **Step 3:** In the browser, as the counselor on the server: build a plan for a student with a self-harm incident. Expected: lines citing 418, quotes visible, and a trace visible in Langfuse.
- [ ] **Step 4:** Run `run_golden.py` against the server's services (over an SSH tunnel) and write the table into the PR.
