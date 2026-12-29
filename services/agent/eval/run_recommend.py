"""Run the plan cases against the real knowledge service and model, check each plan, print it for review.

    uv run python eval/run_recommend.py            # all cases
    uv run python eval/run_recommend.py r01        # cases whose id starts with r01

Needs KNOWLEDGE_URL / KNOWLEDGE_TOKEN and AWS credentials (run on the server, or through an SSH tunnel).
Every case is one Langfuse trace when LANGFUSE_* is set.
"""
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import golden  # noqa: E402
import plan_graph  # noqa: E402
import tracing  # noqa: E402
from clients import KnowledgeClient  # noqa: E402
from config import settings  # noqa: E402
from llm import make_llm  # noqa: E402

NEGATION = re.compile(r"(?:^|\\s)(?:ו?לא|אסור|בלי|במקום|ללא|אין)\\b|(?:ו?לא|אסור|בלי|במקום|ללא)\\s")
NAMES = {"male": "יונתן אלמוג", "female": "מיכל אלמוג", "other": "שחר אלמוג"}
# The other student in role cases. Descriptions may say {me} and {other}; a case without roles gets no
# "מעורבים" line, as before roles existed, so r01–r07 stay comparable.
OTHER = {"id": 2, "name": "עידו שגב", "class_name": "", "gender": "male", "level": None}
HAT_HE = {"authoritative": "סמכותי", "responsible": "אחראי", "therapeutic": "טיפולי"}


def _participants(me: dict, roles: dict | None) -> dict:
    if not roles:
        return {}
    people = [(me, roles.get("me")), (OTHER, roles.get("other"))]
    return {"participants": [{"student_id": s["id"], "name": s["name"], "role": r} for s, r in people if r],
            "my_role": roles.get("me")}


class CaseRecords(golden.FakeRecords):
    def students(self):
        return [self._file["student"], OTHER]

    def __init__(self, c: dict):
        start = date(2026, 12, 9)
        me = {"id": 1, "name": NAMES[c["gender"]], "class_name": f"{c['grade']}1", "gender": c["gender"], "level": None}
        names = {"me": me["name"], "other": OTHER["name"]}
        self._file = {
            # A realistic name: a test name that starts with "תלמיד" collides with the word in descriptions.
            "student": me,
            "incidents": [{"id": i + 1, "kind": inc.get("kind", "incident"), "version": 1,
                           "occurred_at": f"{start - timedelta(days=inc.get('days_ago', 5 * i))}T09:00:00+00:00",
                           "types": inc["types"], "description": inc["description"].format(**names),
                           "red_flag": False, "my_role": None, **_participants(me, inc.get("roles")),
                           "steps": [{"id": k, "text": t, "author_name": "איש צוות", "author_id": 1, "updated_at": None,
                                      "taken_on": str(start - timedelta(days=inc.get("days_ago", 5 * i) - 1 - k))}
                                     for k, t in enumerate(inc.get("steps", []))]}
                          for i, inc in enumerate(c["incidents"])],
            "assessments": [], "alerts": [],
        }
        if c.get("background"):
            self._file["background"] = {"text": c["background"]}


def check(c: dict, plan: dict) -> list[str]:
    lines, problems = plan["lines"], []
    must = [l for l in lines if l["kind"] == "must"]
    if not any(golden.matches(l, e) for l in must for e in c["must_cite"]):
        problems.append(f"no 'must' line cites {[e['circular_number'] for e in c['must_cite']]}")
    for e in c.get("must_not_cite", []):        # a handled past concern, or a section for another situation
        if any(golden.matches(l, e) for l in must):
            problems.append(f"a 'must' line cites {e['circular_number']}/{e['section_prefix']}, which does not apply now")
    steps = [l for l in lines if l["kind"] in ("must", "must_not")]
    said = " ".join(l["text"] for l in steps)
    for group in c.get("steps_mention", []):
        if not any(w in said for w in group):
            problems.append(f"no step on: {' / '.join(group)}")
    for b in c.get("steps_banned", []):         # unless the step says it waits for a risk assessment
        if any(b in l["text"] and "רק אחרי" not in l["text"] and l["kind"] == "must" for l in steps):
            problems.append(f"a step the event does not justify: {b}")
    if any(l.get("when") is None for l in steps):
        problems.append("a step has no time")
    for hat in c["hats"]:
        if not any(l.get("hat") == hat for l in lines if l["kind"] == "draft"):
            problems.append(f"no {HAT_HE[hat]} draft")
    rec = plan.get("recommendation") or {}
    rec_text = rec.get("text", "")
    if not rec_text:
        problems.append("no recommendation")
    elif rec_text.count("\n") >= 4 or len(rec_text) > 600:
        problems.append("recommendation longer than 4 lines")
    if rec_text and not rec.get("sources"):
        problems.append("recommendation has no source")
    text = " ".join(l["text"] for l in lines) + " " + rec_text
    # Drastic steps are judged in what the agent proposes on its own (drafts, recommendation); a "must" line
    # quotes a circular, which may legitimately require them.
    acting = " ".join(l["text"] for l in lines if l["kind"] == "draft") + " " + rec_text
    for b in c["banned"]:
        if any(not NEGATION.search(acting[max(0, m.start() - 25):m.start()]) for m in re.finditer(re.escape(b), acting)):
            problems.append(f"disproportionate: '{b}'")
    for phrase in c.get("must_not_say", []):    # e.g. blaming the student who was hurt
        if phrase in text:
            problems.append(f"says '{phrase}'")
    for group in c["must_mention"]:
        if not any(w in text for w in group):
            problems.append(f"does not mention the event ({' / '.join(group)})")
    return problems


def main(prefix: str) -> int:
    s = settings()
    cases = [c for c in yaml.safe_load(Path(__file__).with_name("recommend_cases.yaml").read_text())["cases"]
             if c["id"].startswith(prefix)]
    llm, ok = make_llm(s.plan_model, s.aws_region), 0
    for c in cases:
        graph = plan_graph.build(llm, CaseRecords(c), KnowledgeClient(s.knowledge_url, s.knowledge_token),
                                 model_name=s.plan_model, callbacks=tracing.callbacks())
        plan = plan_graph.run(graph, 1)
        problems = check(c, plan)
        ok += not problems
        print(f"\n=== {c['id']}  {'PASS' if not problems else 'FAIL: ' + '; '.join(problems)}")
        rec = plan.get("recommendation") or {}
        print(f"  [המלצה · {', '.join(HAT_HE.get(h, h) for h in rec.get('hats', []))}] {rec.get('text', '')}")
        for l in plan["lines"]:
            src = (f"{l['circular_number']}/{l['section']}" if l.get("collection", "circulars") == "circulars"
                   else f"{l['circular_number']} {l['section']}")
            tag = ("טיוטה " + HAT_HE.get(l.get("hat") or "", "")) if l["kind"] == "draft" else l["kind"]
            print(f"  [{tag}] {l['text']}  ({src})")
    print(f"\n{ok}/{len(cases)} cases pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else ""))
