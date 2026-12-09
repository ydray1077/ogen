"""Langfuse tracing for every LLM call. Off when the keys are not set (tests, local runs without an account)."""
from config import settings


def callbacks() -> list:
    s = settings()
    if not (s.langfuse_public_key and s.langfuse_secret_key):
        return []
    from langfuse.langchain import CallbackHandler

    return [CallbackHandler()]
