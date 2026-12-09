import io
import json

from bedrock import BATCH, CohereEmbedder
from tagger import HaikuTagger


class FakeRuntime:
    def __init__(self, reply_text=None):
        self.calls, self.reply_text = [], reply_text

    def invoke_model(self, modelId, body):
        req = json.loads(body)
        self.calls.append((modelId, req))
        return {"body": io.BytesIO(json.dumps({"embeddings": [[0.1] * 3 for _ in req["texts"]]}).encode())}

    def converse(self, **kw):
        self.calls.append(kw)
        return {"output": {"message": {"content": [{"text": self.reply_text}]}}}


def test_embedder_batches_and_input_type():
    rt = FakeRuntime()
    out = CohereEmbedder(rt).embed(["t"] * (BATCH + 5), "document")
    assert len(out) == BATCH + 5
    assert [len(req["texts"]) for _, req in rt.calls] == [BATCH, 5]
    assert {req["input_type"] for _, req in rt.calls} == {"search_document"}
    assert rt.calls[0][0] == "cohere.embed-multilingual-v3"


def test_embedder_query_type():
    rt = FakeRuntime()
    CohereEmbedder(rt).embed(["q"], "query")
    assert rt.calls[0][1]["input_type"] == "search_query"


def test_tagger_keeps_only_allowed_tags():
    t = HaikuTagger(FakeRuntime('הנה: {"tags": ["violence", "weather", "threat"]}'))
    assert t.tags("x", "y") == ["threat", "violence"]


def test_tagger_empty_or_garbage_is_general():
    assert HaikuTagger(FakeRuntime('{"tags": []}')).tags("x", "y") == ["general"]
    assert HaikuTagger(FakeRuntime("לא JSON בכלל")).tags("x", "y") == ["general"]


def test_tagger_uses_haiku_model():
    rt = FakeRuntime('{"tags": []}')
    HaikuTagger(rt).tags("x", "y")
    assert rt.calls[0]["modelId"] == "us.anthropic.claude-haiku-5-5"


def test_tagger_sends_no_temperature():
    rt = FakeRuntime('{"tags": []}')
    HaikuTagger(rt).tags("x", "y")
    assert "temperature" not in rt.calls[0]["inferenceConfig"]


class ReasoningRuntime(FakeRuntime):
    def converse(self, **kw):
        self.calls.append(kw)
        return {"output": {"message": {"content": [{"reasoningContent": {"reasoningText": {"text": "..."}}},
                                                   {"text": '{"tags": ["threat"]}'}]}}}


def test_tagger_reads_text_after_reasoning_block():
    assert HaikuTagger(ReasoningRuntime()).tags("x", "y") == ["threat"]


class Throttled(Exception):
    response = {"Error": {"Code": "ThrottlingException"}}


class FlakyRuntime(FakeRuntime):
    def __init__(self, fails):
        super().__init__()
        self.fails = fails

    def invoke_model(self, modelId, body):
        if self.fails:
            self.fails -= 1
            raise Throttled()
        return super().invoke_model(modelId, body)


def test_embedder_backs_off_on_throttling():
    rt = FlakyRuntime(fails=2)
    out = CohereEmbedder(rt, sleep=lambda s: None).embed(["a", "b"], "document")
    assert len(out) == 2


def test_embedder_gives_up_after_retries():
    import pytest
    rt = FlakyRuntime(fails=99)
    with pytest.raises(Throttled):
        CohereEmbedder(rt, sleep=lambda s: None).embed(["a"], "document")
