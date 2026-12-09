"""Write a service's OpenAPI document to contracts/openapi/<service>.json.

Run from the repo root: `cd services/<service> && uv run python ../../scripts/export_openapi.py <service>`.
Settings are filled with placeholders, so no database or secret is needed.
"""
import json
import os
import sys
from pathlib import Path

service = sys.argv[1]
root = Path(__file__).resolve().parent.parent
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://x:x@localhost:5432/x")
os.environ.setdefault("SERVICE_TOKENS", "frontend:placeholder-token")
for var in ("RECORDS_URL", "KNOWLEDGE_URL"):
    os.environ.setdefault(var, "http://placeholder")
for var in ("RECORDS_TOKEN", "KNOWLEDGE_TOKEN"):
    os.environ.setdefault(var, "placeholder-token")
sys.path.insert(0, str(root / "services" / service))

from main import app  # noqa: E402

out = root / "contracts" / "openapi" / f"{service}.json"
out.write_text(json.dumps(app.openapi(), indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"wrote {out.relative_to(root)}")
