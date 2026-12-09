"""Risk assessment for one student: load → patterns → anonymize → rate (one LLM call) → check → score → why → write."""
import json
from datetime import datetime
from typing import TypedDict

import yaml
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph

import risk_math as rm
import skills_info
from anonymize import anonymize
from errors import ApiError
from plan_graph import _fence, text_of

ROLES = {"initiator", "target", "witness", "involved"}
EMOTIONS = {"anger", "fear", "sadness", "shame", "unclear"}


class State(TypedDict, total=False):
    assessment_id: int
    student_id: int
    now: datetime
    file: dict
    patterns: dict
    code: dict
    text: str
    aliases: dict
    raw: dict
    model: dict
    result: dict
    written: dict


def _parse(raw: str) -> dict:
    data = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
    if not isinstance(data, dict) or not isinstance(data.get("dimensions", {}), dict):
        raise ValueError("not an object with dimensions")
    return data


def _emotion(v) -> dict | None:
    if not isinstance(v, dict) or v.get("state") not in EMOTIONS:
        return None
    try:
        intensity = int(v.get("intensity", 1))
    except (TypeError, ValueError):
        return None
    return {"state": v["state"], "intensity": min(3, max(1, intensity))}


def _restore(result: dict, aliases: dict[str, str]) -> dict:
    def sub(t: str) -> str:
        for alias in sorted(aliases, key=len, reverse=True):
            t = t.replace(alias, aliases[alias])
        return t

    out = json.loads(json.dumps(result))
    for w in out["why"]:
        w["text"] = sub(w["text"])
    for d in out["dimensions"].values():
        if d.get("quotes"):
            d["quotes"] = [sub(q) for q in d["quotes"]]
    return out


def build(llm, records, model_name: str = "", callbacks: list | None = None):
    scale = yaml.safe_load(skills_info.read("scale.yaml"))

    def load(s: State) -> State:
        return {"file": records.file(s["student_id"])}

    def pats(s: State) -> State:
        p = rm.patterns(s["file"], s["now"])
        return {"patterns": p, "code": rm.code_scores(p)}

    def anon(s: State) -> State:
        text, aliases = anonymize(s["file"], records.students(), records.staff_names())
        return {"text": text, "aliases": aliases}

    def rate(s: State) -> State:
        human = (f"דפוסים שחושבו בקוד (לידיעה בלבד): {json.dumps(s['patterns'], ensure_ascii=False)}\n\n"
                 f"<file>\n{_fence(s['text'])}\n</file>")
        messages = [SystemMessage(skills_info.read("rubric.md")), HumanMessage(human)]
        config = {"callbacks": callbacks or [], "run_name": "risk-assessment",
                  "metadata": {"assessment_id": s["assessment_id"], "skill_version": skills_info.version()}}

        def ask(msgs) -> str:
            try:
                return text_of(llm.invoke(msgs, config=config).content)
            except ApiError:
                raise
            except Exception as e:
                raise ApiError(502, "AI_UNAVAILABLE", "The model did not answer") from e

        raw = ask(messages)
        try:
            return {"raw": _parse(raw)}
        except (ValueError, KeyError, TypeError) as e:
            raw = ask(messages + [HumanMessage(f"התשובה לא הייתה JSON תקין ({e}). החזר JSON בלבד בפורמט שהוגדר.")])
            try:
                return {"raw": _parse(raw)}
            except (ValueError, KeyError, TypeError) as e2:
                raise ApiError(502, "AI_UNAVAILABLE", "The model did not return a valid rating") from e2

    def check(s: State) -> State:
        return {"model": rm.check_quotes(s["raw"].get("dimensions") or {}, s["text"])}

    def scored(s: State) -> State:
        red = s["patterns"]["red_flags"] > 0
        total, level, escalate = rm.score(s["code"], s["model"], scale, has_red_flag=red)
        role = s["raw"].get("inferred_role")
        dims = {**{d: {"score": v, "source": "code"} for d, v in s["code"].items()},
                **rm.effective(s["model"], scale, has_red_flag=red)}
        return {"result": {
            "patterns": {**s["patterns"], "total": total}, "dimensions": dims,
            "why": rm.why(s["code"], s["model"], s["patterns"], scale, has_red_flag=red),
            "level": level, "escalate": escalate, "suggested_emotion": _emotion(s["raw"].get("suggested_emotion")),
            "inferred_role": role if role in ROLES else None,
            "skill_version": skills_info.version(), "model": model_name or "unknown"}}

    def write(s: State) -> State:
        # Names never went to the model; reviewers, who already see the file, get them back in quotes and why.
        return {"written": records.put_result(s["assessment_id"], _restore(s["result"], s["aliases"]))}

    g = StateGraph(State)
    steps = [("load", load), ("patterns", pats), ("anonymize", anon), ("rate", rate), ("check", check),
             ("score", scored), ("write", write)]
    for name, fn in steps:
        g.add_node(name, fn)
    g.set_entry_point("load")
    for (a, _), (b, _) in zip(steps, steps[1:]):
        g.add_edge(a, b)
    g.add_edge("write", END)
    return g.compile()


def run(graph, assessment_id: int, student_id: int, now: datetime) -> dict:
    return graph.invoke({"assessment_id": assessment_id, "student_id": student_id, "now": now})["written"]
