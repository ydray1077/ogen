import json
from pathlib import Path

import yaml

import golden
from test_plan_graph import FakeLLM

EVAL = Path(__file__).resolve().parent.parent / "eval"
REC = Path(__file__).parent / "recordings"


def test_matches_by_circular_and_section_prefix():
    chunk = {"circular_number": "418", "section": "4.1"}
    assert golden.matches(chunk, {"circular_number": "418", "section_prefix": "4"})
    assert golden.matches(chunk, {"circular_number": "418", "section_prefix": ""})
    assert not golden.matches(chunk, {"circular_number": "418", "section_prefix": "5"})
    assert not golden.matches(chunk, {"circular_number": "492", "section_prefix": "4"})
    assert not golden.matches({"circular_number": "418", "section": "41.2"}, {"circular_number": "418", "section_prefix": "4"})


def test_score_case():
    expect = [{"circular_number": "418", "section_prefix": "4"}]
    retrieved = [{"circular_number": "492", "section": "3.2", "tags": ["violence"]},
                 {"circular_number": "418", "section": "4.1", "tags": ["self_harm_concern"]}]
    lines = [{"circular_number": "418", "section": "4.1", "tags": None}]
    assert golden.score(retrieved, lines, expect) == {"hit": True, "cited": True, "clean": True}
    lines2 = lines + [{"circular_number": "443", "section": "3.2"}]
    assert golden.score(retrieved, lines2, expect)["clean"] is False
    draft = {"circular_number": "IL7", "section": "עמ' 12", "collection": "psychology"}
    assert golden.score(retrieved, lines + [draft], expect)["clean"] is True


def test_golden_file_is_well_formed():
    data = yaml.safe_load((EVAL / "golden.yaml").read_text(encoding="utf-8"))
    assert data["status"] in ("draft", "approved")
    cases = data["cases"]
    assert len(cases) >= 10
    assert len({c["id"] for c in cases}) == len(cases)
    for c in cases:
        assert c["incidents"] and c["expect"]
        for i in c["incidents"]:
            assert set(i["types"]) <= {"violence", "harassment", "threat", "verbal_abuse", "self_harm_concern", "other"}


def test_recorded_cases_give_recorded_verdicts():
    recordings = sorted(REC.glob("*.json"))
    assert len(recordings) >= 3
    for path in recordings:
        rec = json.loads(path.read_text(encoding="utf-8"))
        case = golden.case(rec["case_id"])
        said = rec["llm"]
        llm = FakeLLM(*(said[k] for k in ("plan-analyze", "plan-duties", "plan-recommend") if k in said),
                      select=[said["plan-select"]], order=[said[k] for k in ("plan-order",) if k in said])
        result = golden.run_case(case, llm, golden.ReplayKnowledge(rec["retrieved"]))
        assert result["verdict"] == rec["verdict"], path.name
