"""Action plan: load → anonymize → search → write (one LLM call) → verify → save."""
import json
import re
from typing import Any, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph

import skills_info
from anonymize import TYPE_LABELS, anonymize
from errors import ApiError
from verify import check

K = 8
QUERY_CHARS = 2000


class State(TypedDict, total=False):
    student_id: int
    file: dict
    types: list[str]
    text: str
    aliases: dict
    chunks: list[dict]
    lines: list[dict]
    kept: list[dict]
    removed: int
    plan: dict


def text_of(content) -> str:
    """Model output as text: a plain string, or the text blocks of a block list (skipping reasoning blocks)."""
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type", "text") == "text")


EMOTION_LABELS = {"anger": "כעס", "fear": "פחד / חרדה", "sadness": "עצב / הסתגרות", "shame": "בושה",
                  "unclear": "לא ברור"}


def _dial(e: dict | None) -> str:
    """The staff-confirmed emotional state, label and intensity only (never who set it)."""
    if not e or e.get("state") not in EMOTION_LABELS or e["state"] == "unclear":
        return "לא ברור"
    return f"{EMOTION_LABELS[e['state']]} (עוצמה {e.get('intensity', 1)})"


def restore_names(text: str, aliases: dict[str, str]) -> str:
    """Aliases back to names for staff. Matched by the alias letter, whatever gender form the model used
    ("תלמיד א'" for "תלמידה א'"). A letter the file never gave becomes "תלמיד אחר", so staff are never
    pointed at the wrong child."""
    by_letter = {a.rstrip("'")[-1]: name for a, name in aliases.items()}
    return re.sub(r"תלמיד(?:ה|/ה)? ([\u05D0-\u05EA])'",
                  lambda m: by_letter.get(m.group(1), "תלמיד אחר"), text)


def _fence(text: str) -> str:
    """Incident text is data. Strip anything that could close or reopen the <file> fence."""
    return text.replace("<file>", "").replace("</file>", "")


def _parse(raw: str) -> list[dict]:
    start, end = raw.index("{"), raw.rindex("}") + 1
    data = json.loads(raw[start:end])
    lines = data["lines"]
    if not isinstance(lines, list):
        raise ValueError("lines is not a list")
    return lines


def build(llm, records, knowledge, model_name: str = "", callbacks: list | None = None):
    def load(s: State) -> State:
        f = records.file(s["student_id"])
        incidents = [i for i in f["incidents"] if i.get("kind", "incident") == "incident"]
        if not incidents:  # sessions alone are context, not something a circular is searched for
            raise ApiError(409, "NOTHING_TO_PLAN", "No incidents logged for this student")
        types = sorted({t for i in incidents for t in i["types"]})
        return {"file": f, "types": types}

    def anon(s: State) -> State:
        text, aliases = anonymize(s["file"], records.students(), records.staff_names())
        return {"text": text, "aliases": aliases}

    def search(s: State) -> State:
        return {"chunks": knowledge.search(s["text"][:QUERY_CHARS], s["types"], K)}

    def _ask(messages, config) -> str:
        try:
            return text_of(llm.invoke(messages, config=config).content)
        except ApiError:
            raise
        except Exception as e:  # Bedrock: throttling, timeout, validation
            raise ApiError(502, "AI_UNAVAILABLE", "The model did not answer") from e

    def write(s: State) -> State:
        sources = "\n\n".join(f"[{c['chunk_id']}] ({c['circular_title']}, סעיף {c['section']})\n{c['text']}"
                              for c in s["chunks"]) or "(לא נמצאו סעיפים)"
        approaches = skills_info.read("emotion-approaches.md")
        human = (f"סוגי האירועים בתיק: {', '.join(TYPE_LABELS.get(t, t) for t in s['types'])}\n"
                 f"מצב רגשי שאושר: {_dial(s['file'].get('emotion'))}\n\nהתיק:\n<file>\n{_fence(s['text'])}\n</file>\n\nסעיפים מחוזרי המנכ\"ל:\n{sources}\n\n"
                 f"גישות לפי מצב רגשי:\n{approaches}")
        messages = [SystemMessage(skills_info.read("plan-prompt.md")), HumanMessage(human)]
        config = {"callbacks": callbacks or [], "run_name": "action-plan",
                  "metadata": {"student_alias": "תלמיד א'", "skill_version": skills_info.version()}}
        raw = _ask(messages, config)
        try:
            return {"lines": _parse(raw)}
        except (ValueError, KeyError, TypeError) as e:
            retry = messages + [HumanMessage(f"התשובה הקודמת לא הייתה JSON תקין ({e}). החזר JSON בלבד בפורמט שהוגדר.")]
            raw = _ask(retry, config)
            try:
                return {"lines": _parse(raw)}
            except (ValueError, KeyError, TypeError) as e2:
                raise ApiError(502, "AI_UNAVAILABLE", "The model did not return a valid plan") from e2

    def verify_node(s: State) -> State:
        retrieved = {c["chunk_id"]: c for c in s["chunks"]}
        kept, removed = check(s["lines"], retrieved, set(s["types"]))
        by_date: dict[str, dict] = {}
        for e in sorted(s["file"]["incidents"], key=lambda e: e["occurred_at"]):
            by_date[e["occurred_at"][:10]] = {"date": e["occurred_at"][:10], "kind": e.get("kind", "incident"),
                                              "types": e["types"]}
        for line in kept:
            # The model wrote with aliases; staff read real names. Names never went to the model.
            line["text"] = restore_names(line["text"], s["aliases"])
            line["entry"] = by_date.get((line.get("entry") or "")[:10])
        return {"kept": kept, "removed": removed}

    def save(s: State) -> State:
        counts = knowledge.coverage(s["types"])  # the whole corpus, not just the top 8
        plan = {"lines": s["kept"], "removed_lines": s["removed"],
                "not_found_types": [t for t in s["types"] if not counts.get(t)],
                "skill_version": skills_info.version(), "model": model_name or "unknown"}
        return {"plan": records.save_plan(s["student_id"], plan)}

    g = StateGraph(State)
    for name, fn in [("load", load), ("anonymize", anon), ("search", search), ("write", write),
                     ("verify", verify_node), ("save", save)]:
        g.add_node(name, fn)
    g.set_entry_point("load")
    for a, b in [("load", "anonymize"), ("anonymize", "search"), ("search", "write"), ("write", "verify"),
                 ("verify", "save")]:
        g.add_edge(a, b)
    g.add_edge("save", END)
    return g.compile()


def run(graph, student_id: int, config: dict[str, Any] | None = None) -> dict:
    return graph.invoke({"student_id": student_id}, config=config or {})["plan"]
