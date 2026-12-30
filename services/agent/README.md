# agent

LangGraph agent on Bedrock. Step 2: action plans.

`POST /plans {student_id}` (headers `X-Service-Token`, `X-Staff-Id`). It:
1. **checks the permission:** asks records whether the staff member has `plan.create`,
2. **loads:** gets the student's file from records,
3. **anonymizes:** the model never sees names or classes,
4. **searches:** asks knowledge for sections matching the file's incident types (plus `general`),
5. **writes:** makes one Claude call, which returns `chunk_id`s only,
6. **verifies:** keeps only lines whose chunk was retrieved and is tagged for one of the file's types, and attaches the **verbatim paragraph** with circular number, title and section,
7. **saves:** stores the plan in records.

Every LLM call is traced in Langfuse when `LANGFUSE_*` is set.

Domain rules live in `skills/` (`plan-prompt.md`, `plan-analyze.md`, `plan-duties.md`, `plan-recommend.md`, `rubric.md`). Each plan stores the content hash of that folder as `skill_version`.

```bash
cp .env.example .env
uv sync
uv run python get_names_model.py   # the model that finds names in free text (names.py)
uv run uvicorn main:app --host 127.0.0.1 --port 8003
uv run pytest -q          # no network: records/knowledge mocked with respx, the LLM faked
```
