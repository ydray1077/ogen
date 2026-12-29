"""Run the golden citation set against the real knowledge service and the real model.

    uv run python eval/run_golden.py            # print a table
    uv run python eval/run_golden.py --record   # also refresh tests/recordings/<case>.json for the CI replay

Needs KNOWLEDGE_URL / KNOWLEDGE_TOKEN (e.g. an SSH tunnel to the server) and AWS credentials with Bedrock access.
Each case is one trace in Langfuse when LANGFUSE_* is set.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import golden  # noqa: E402
import tracing  # noqa: E402
from clients import KnowledgeClient  # noqa: E402
from config import settings  # noqa: E402
from llm import make_llm  # noqa: E402

REC = Path(__file__).resolve().parent.parent / "tests" / "recordings"


class Recorder:
    """Keeps the last answer of each step by its name: steps run side by side, so their order says nothing."""
    def __init__(self, llm):
        self.llm, self.raw = llm, {}

    def invoke(self, messages, config=None):
        from plan_graph import text_of

        out = self.llm.invoke(messages, config=config)
        self.raw[config["run_name"]] = text_of(out.content)
        return out


def main(record: bool) -> int:
    s = settings()
    data = golden.load()
    llm = make_llm(s.plan_model, s.aws_region)
    rows, passed = [], 0
    for c in data["cases"]:
        knowledge = golden.RecordingKnowledge(KnowledgeClient(s.knowledge_url, s.knowledge_token))
        rec_llm = Recorder(llm)
        result = golden.run_case(c, rec_llm, knowledge, callbacks=tracing.callbacks(), model_name=s.plan_model)
        v = result["verdict"]
        ok = v["hit"] and v["cited"] and v["clean"]
        passed += ok
        cites = ", ".join(f"{l['circular_number']}/{l['section']}" for l in result["plan"]["lines"]) or "-"
        rows.append((c["id"], v["hit"], v["cited"], v["clean"], cites))
        if record:
            short = c["id"].split("-")[0]
            (REC / f"{short}.json").write_text(json.dumps(
                {"case_id": c["id"], "source": "run_golden.py --record", "retrieved": result["retrieved"],
                 "llm": {k: a for k, a in rec_llm.raw.items() if k != "plan-edit"}, "verdict": v}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"golden set ({data['status']}): {passed}/{len(rows)} fully correct\n")
    print("| case | hit | cited | clean | cited sections |\n|---|---|---|---|---|")
    for r in rows:
        print("| " + " | ".join(str(x) for x in r) + " |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main("--record" in sys.argv))
