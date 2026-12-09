# knowledge

Director-general circulars as searchable chunks (RAG). FastAPI + PostgreSQL with pgvector.

- `corpus.py` reads the export (one folder per circular with `manifest.json`), skips headers, OCR files and the home page, de-duplicates circular numbers, and cuts sections into paragraph chunks of ≤ 900 characters that are exact substrings of the source.
- `ingest.py <root>` tags each chunk with Claude Haiku (incident types, or `general`), embeds it with Cohere Multilingual (Hebrew) and stores it. Re-running replaces each circular.
- `POST /search {query, types, k}` returns chunks whose tags match the types or `general`, nearest first. `GET /chunks?ids=` returns chunks by id. Both need `X-Service-Token`.

```bash
cp .env.example .env
uv sync
uv run python ingest.py /path/to/Circulars_Ogen   # needs AWS credentials with Bedrock access
uv run uvicorn main:app --host 127.0.0.1 --port 8002
TEST_DATABASE_URL=postgresql+psycopg://...knowledge_test uv run pytest -q   # tests never call AWS
```
