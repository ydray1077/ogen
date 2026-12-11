"""Suggested roles for the students on an incident, while the staff are still writing it.

Names never reach the model: the description goes through the anonymizer, and students the text does not
mention still get an alias so the model can place them. Students who share a name cannot be told apart in
the text, so they get no suggestion. Anything that goes wrong yields {} — the form then keeps what it has."""
import json
import re
from collections import defaultdict
from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage

from anonymize import ALIAS_WORD, LETTERS, anonymize
from plan_graph import text_of

ROLES = ("initiator", "target", "witness", "involved")
MIN_CHARS = 10
PROMPT = (Path(__file__).parent / "skills" / "roles-suggest.md").read_text(encoding="utf-8")


def suggest(llm, description: str, students: list[dict], staff_names: list[str],
            callbacks: list | None = None, roster: list[dict] | None = None) -> dict[int, str]:
    """students: the ones picked on the entry. roster: every student, so names and classes of students who are
    mentioned but not picked are removed too."""
    if len(students) < 2 or len(description.strip()) < MIN_CHARS:
        return {}
    try:
        return _suggest(llm, description, students, staff_names, callbacks or [], roster or [])
    except Exception:   # noqa: BLE001 — a suggestion is optional help; never fail the form over it
        return {}


def _suggest(llm, description, students, staff_names, callbacks, roster) -> dict[int, str]:
    ids_by_name: dict[str, list[int]] = defaultdict(list)
    for s in students:
        ids_by_name[s["name"].strip()].append(s["id"])
    me, *rest = students
    entry = {"occurred_at": "", "types": [], "kind": "session", "description": description}
    others = rest + [s for s in roster if s.get("name", "").strip() not in ids_by_name]
    text, aliases = anonymize({"student": me, "incidents": [entry]}, others, staff_names)
    text = text.split(" | ", 2)[-1].strip()
    alias_of = {name: a for a, name in aliases.items() if name in ids_by_name}   # only picked students are asked about
    genders = {s["name"].strip(): s.get("gender") for s in students}
    used = len(aliases)
    for name in ids_by_name:                       # picked but not mentioned in the text: next free letter
        if name not in alias_of:
            alias_of[name] = f"{ALIAS_WORD.get(genders.get(name), 'תלמיד')} {LETTERS[used]}'"
            used += 1
    listed = "\n".join(f"- {a}" for a in alias_of.values())
    reply = llm.invoke([SystemMessage(PROMPT),
                        HumanMessage(f"<students>\n{listed}\n</students>\n<text>\n{text}\n</text>")],
                       config={"callbacks": callbacks, "run_name": "roles-suggest"})
    raw = text_of(reply.content)
    m = re.search(r"\{.*\}", raw, re.S)
    answer = json.loads(m.group(0)) if m else {}
    out: dict[int, str] = {}
    for name, alias in alias_of.items():
        role = answer.get(alias) if isinstance(answer, dict) else None
        if role in ROLES and len(ids_by_name[name]) == 1:
            out[ids_by_name[name][0]] = role
    return out
