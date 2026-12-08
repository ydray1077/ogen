import llm


def test_llm_has_no_temperature_and_room_for_reasoning():
    m = llm.make_llm("us.anthropic.claude-sonnet-5-5", "us-east-1")
    assert m.temperature is None
    assert m.max_tokens >= 8000


def test_llm_client_timeouts_bounded():
    cfg = llm.boto_config()
    assert cfg.read_timeout <= 60
    assert cfg.retries["max_attempts"] <= 2
