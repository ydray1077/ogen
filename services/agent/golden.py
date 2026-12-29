"""Golden citation set: synthetic cases with the circular sections a correct plan should rest on."""
from datetime import date, timedelta
from pathlib import Path

import yaml

import plan_graph

FILE = Path(__file__).with_name("eval") / "golden.yaml"


def load() -> dict:
    return yaml.safe_load(FILE.read_text(encoding="utf-8"))


def case(case_id: str) -> dict:
    return next(c for c in load()["cases"] if c["id"] == case_id)


def matches(chunk: dict, expect: dict) -> bool:
    if chunk.get("circular_number") != expect["circular_number"]:
        return False
    prefix, section = expect.get("section_prefix", ""), chunk.get("section", "")
    return not prefix or section == prefix or section.startswith(prefix + ".")


def score(retrieved: list[dict], lines: list[dict], expect: list[dict]) -> dict:
    by_id = {c.get("chunk_id"): c for c in retrieved}
    lines = [l for l in lines if l.get("collection", "circulars") == "circulars"]   # drafts rest on professional sources
    expected_circulars = {e["circular_number"] for e in expect}
    hit = any(matches(c, e) for c in retrieved for e in expect)
    cited = any(matches(line, e) for line in lines for e in expect)
    clean = all(line.get("circular_number") in expected_circulars
                or "general" in (by_id.get(line.get("chunk_id"), {}).get("tags") or [])
                for line in lines)
    return {"hit": hit, "cited": cited, "clean": clean}


class FakeRecords:
    """Stands in for records: a synthetic file, nothing saved."""

    def __init__(self, c: dict):
        start = date(2026, 12, 1)
        self._file = {
            "student": {"id": 1, "name": "תלמיד בדיקה", "class_name": "ט1", "level": None},
            "incidents": [{"id": i + 1, "version": 1, "occurred_at": f"{start - timedelta(days=7 * i)}T09:00:00+00:00",
                           "types": inc["types"], "description": inc["description"], "red_flag": False, "my_role": None}
                          for i, inc in enumerate(c["incidents"])],
            "assessments": [], "alerts": [],
        }

    def file(self, student_id):
        return self._file

    def students(self):
        return [self._file["student"]]

    def staff_names(self):
        return []

    def save_plan(self, student_id, plan):
        return {**plan, "version": 0}


class ReplayKnowledge:
    def __init__(self, retrieved: list[dict]):
        self.last = retrieved

    def search(self, query, types, k=8, collection="circulars"):
        return []

    def sections(self, ids=None):
        """Every recorded chunk stands for its whole section."""
        return [{"section_id": c["chunk_id"], "chapter": "", "chars": len(c["text"]), "chunks": [c],
                 **{k: c[k] for k in ("circular_number", "circular_title", "section", "section_title")}}
                for c in self.last if ids is None or c["chunk_id"] in ids]

    def coverage(self, types):
        return {t: 1 for t in types}

    def regulations(self):
        return None


class RecordingKnowledge:
    """Wraps the real knowledge client and keeps the circular passages the plan read."""

    def __init__(self, inner):
        self.inner, self.last = inner, []

    def search(self, query, types, k=8, collection="circulars"):
        return self.inner.search(query, types, k, collection=collection)

    def sections(self, ids=None):
        out = self.inner.sections(ids)
        if ids:
            self.last = [c for s in out for c in s["chunks"]]
        return out

    def coverage(self, types):
        return self.inner.coverage(types)

    def regulations(self):
        """The eval measures the circulars alone, whatever regulations the school uploaded."""
        return None


def run_case(c: dict, llm, knowledge, callbacks=None, model_name="") -> dict:
    graph = plan_graph.build(llm, FakeRecords(c), knowledge, model_name=model_name, callbacks=callbacks)
    plan = plan_graph.run(graph, 1)
    verdict = score(knowledge.last, plan["lines"], c["expect"])
    return {"verdict": verdict, "plan": plan, "retrieved": knowledge.last}
