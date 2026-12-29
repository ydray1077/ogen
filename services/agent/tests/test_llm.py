import llm
from config import Settings


def test_llm_has_no_temperature_and_room_for_reasoning():
    m = llm.make_llm("us.anthropic.claude-haiku-5-5", "us-east-1")
    assert m.temperature is None
    assert m.max_tokens >= 16000
    # Without a limit on thinking, Haiku spent the whole budget on it and returned no plan.
    assert m.additional_model_request_fields == {"output_config": {"effort": "low"}}


def test_no_model_the_course_account_blocks():
    """Policy deny-bedrock-above-sonnet: a Sonnet, Opus or Fable default would fail only on the live server."""
    for field in ("plan_model", "suggest_model"):
        assert "haiku" in Settings.model_fields[field].default


def test_llm_client_timeouts_bounded():
    cfg = llm.boto_config()
    assert cfg.read_timeout <= 60
    assert cfg.retries["max_attempts"] <= 2
