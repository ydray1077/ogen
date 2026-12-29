"""Opt-in: one real call to the configured model through the same client the agent uses. OGEN_LIVE=1 to run."""
import os

import pytest
from langchain_core.messages import HumanMessage

import llm
from config import Settings
from plan_graph import text_of


@pytest.mark.skipif(os.environ.get("OGEN_LIVE") != "1", reason="set OGEN_LIVE=1 to call Bedrock")
def test_live_model_returns_text():
    m = llm.make_llm(Settings.model_fields["plan_model"].default, "us-east-1")
    out = text_of(m.invoke([HumanMessage('החזר JSON בלבד: {"ok": true}')]).content)
    assert "ok" in out
