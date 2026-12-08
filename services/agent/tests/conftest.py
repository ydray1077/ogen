import os

os.environ.update({
    "RECORDS_URL": "http://records.test",
    "KNOWLEDGE_URL": "http://knowledge.test",
    "RECORDS_TOKEN": "agent-at-records-token",
    "KNOWLEDGE_TOKEN": "agent-at-knowledge-token",
    "SERVICE_TOKENS": "frontend:frontend-at-agent-token",
})
for k in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
    os.environ.pop(k, None)
