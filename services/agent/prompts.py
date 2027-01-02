"""Prompts that are edited in Langfuse, without a deploy. The file in skills/ is the safety net: the app uses it when the
Langfuse keys are not set (tests, local runs) and when the prompt cannot be read, so Langfuse never stops the app."""
import logging
from contextlib import nullcontext

import skills_info
from config import settings

log = logging.getLogger(__name__)


def get(name: str):
    """(text, link). The text is the version labelled "production"; the library keeps it in memory for 60 seconds.
    Call the model inside `with link:`, so its trace shows which version it used."""
    s = settings()
    if s.langfuse_public_key and s.langfuse_secret_key:
        try:
            from langfuse import get_client, propagate_attributes

            prompt = get_client().get_prompt(name, label="production", max_retries=0, fetch_timeout_seconds=2)
            return prompt.prompt, propagate_attributes(prompt=prompt)
        except Exception:   # noqa: BLE001 — not created yet, no network: the file is as good
            log.warning("prompt %s was not read from Langfuse; using the file", name, exc_info=True)
    return skills_info.read(f"{name}.md"), nullcontext()
