"""Prompts come from Langfuse when it answers, and from the file in skills/ when it does not."""
from contextlib import nullcontext
from types import SimpleNamespace

import langfuse

import prompts
import roles_suggest
import skills_info
from test_plan_graph import FakeLLM
from test_roles_suggest import ALON, NOAM, answer

FILE = skills_info.read("roles-suggest.md")


def with_keys(monkeypatch, get_prompt):
    monkeypatch.setattr(prompts, "settings", lambda: SimpleNamespace(langfuse_public_key="pk", langfuse_secret_key="sk"))
    monkeypatch.setattr(langfuse, "get_client", lambda: SimpleNamespace(get_prompt=get_prompt))


def test_without_keys_the_file_is_used():
    assert prompts.get("roles-suggest")[0] == FILE


def test_the_production_version_reaches_the_model_and_is_linked(monkeypatch):
    asked, linked = [], []
    v2 = SimpleNamespace(name="roles-suggest", version=2, prompt="הנחיה חדשה")
    with_keys(monkeypatch, lambda name, **kw: asked.append((name, kw["label"])) or v2)
    monkeypatch.setattr(langfuse, "propagate_attributes", lambda prompt: linked.append(prompt.version) or nullcontext())
    llm = FakeLLM(answer({"תלמיד א'": "initiator", "תלמיד ב'": "target"}))
    out = roles_suggest.suggest(llm, "אלון מזרחי קילל את נועם פרץ בהפסקה", [ALON, NOAM], staff_names=[])
    assert out == {6: "initiator", 2: "target"}
    assert "הנחיה חדשה" in llm.prompts[0] and FILE not in llm.prompts[0]
    assert asked == [("roles-suggest", "production")] and linked == [2]


def test_when_langfuse_fails_the_file_is_used(monkeypatch):
    def down(*a, **k):
        raise RuntimeError("no network")
    with_keys(monkeypatch, down)
    assert prompts.get("roles-suggest")[0] == FILE
