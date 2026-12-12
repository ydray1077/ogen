from datetime import datetime, timezone

import yaml

import risk_math as rm
import skills_info

NOW = datetime(2026, 12, 9, tzinfo=timezone.utc)
SCALE = yaml.safe_load(skills_info.read("scale.yaml"))


def entry(days_ago, types=("violence",), kind="incident", red_flag=False, role=None):
    d = NOW.timestamp() - days_ago * 86400
    return {"occurred_at": datetime.fromtimestamp(d, timezone.utc).isoformat(), "types": list(types), "kind": kind,
            "red_flag": red_flag, "description": "x", "my_role": role}


def test_patterns_count_incidents_only():
    f = {"incidents": [entry(2), entry(10, ("violence", "threat")), entry(40), entry(3, (), "session"),
                       entry(5, (), "session", red_flag=True)]}
    p = rm.patterns(f, NOW)
    assert p["incidents_30"] == 2 and p["incidents_prev_30"] == 1 and p["incidents_90"] == 3
    assert p["repeated_types"] == {"violence": 3}
    assert p["red_flags"] == 1 and p["sessions_30"] == 2


def test_patterns_sessions_only():
    p = rm.patterns({"incidents": [entry(1, (), "session")]}, NOW)
    assert p["incidents_30"] == 0 and rm.code_scores(p) == {"frequency": 0, "trend": 0}


def test_code_scores():
    assert rm.code_scores({"incidents_30": 3, "incidents_prev_30": 0})["frequency"] == 3
    assert rm.code_scores({"incidents_30": 1, "incidents_prev_30": 0}) == {"frequency": 1, "trend": 0}
    assert rm.code_scores({"incidents_30": 2, "incidents_prev_30": 1})["trend"] == 2
    assert rm.code_scores({"incidents_30": 3, "incidents_prev_30": 1})["trend"] == 3
    assert rm.code_scores({"incidents_30": 1, "incidents_prev_30": 1})["trend"] == 1
    assert rm.code_scores({"incidents_30": 0, "incidents_prev_30": 2})["trend"] == 0


def test_check_quotes_clamps_drops_and_marks_unsupported():
    text = "2026-12-01 | אלימות | תלמיד א' דחף   ילד בהפסקה"
    dims = {"severity": {"score": 7, "quotes": ["דחף ילד בהפסקה", "לא כתוב בתיק"]},
            "role": {"score": 2, "quotes": ["המצאה"]},
            "red_flag_signs": {"score": -1, "quotes": []}}
    out = rm.check_quotes(dims, text)
    assert out["severity"] == {"score": 3, "quotes": ["דחף ילד בהפסקה"], "unsupported": False}
    assert out["role"]["score"] == 0 and out["role"]["unsupported"] is True
    assert out["red_flag_signs"]["score"] == 0
    assert out["protective_factors"]["score"] == 0  # missing dimension


def test_score_levels_and_escalation():
    zero = {k: {"score": 0} for k in ("severity", "role", "red_flag_signs", "protective_factors")}
    assert rm.score({"frequency": 0, "trend": 0}, zero, SCALE, has_red_flag=False) == (0.0, 1, False)
    mid = {**zero, "severity": {"score": 2}}
    assert rm.score({"frequency": 1, "trend": 1}, mid, SCALE, has_red_flag=False)[1] == 2  # 1+1+3 = 5
    high = {**zero, "severity": {"score": 3}, "role": {"score": 2}}
    assert rm.score({"frequency": 3, "trend": 3}, high, SCALE, has_red_flag=False)[1:] == (4, True)  # 11.5
    flag = {**zero, "red_flag_signs": {"score": 3}}
    total, level, esc = rm.score({"frequency": 0, "trend": 0}, flag, SCALE, has_red_flag=True)
    assert esc is True and level == 4  # 6.0, but a clear danger is the top level
    two = {**zero, "red_flag_signs": {"score": 2}}
    assert rm.score({"frequency": 0, "trend": 0}, two, SCALE, has_red_flag=False)[1:] == (2, False)  # 4.0
    quiet = {**flag, "protective_factors": {"score": 3}}
    assert rm.score({"frequency": 0, "trend": 0}, quiet, SCALE, has_red_flag=False)[1:] == (4, True)  # sessions only
    protective = {**mid, "protective_factors": {"score": 3}}
    assert rm.score({"frequency": 1, "trend": 1}, protective, SCALE, has_red_flag=False)[0] == 2.0


def test_red_flag_floor():
    zero = {k: {"score": 0} for k in ("severity", "role", "red_flag_signs", "protective_factors")}
    total, _, _ = rm.score({"frequency": 0, "trend": 0}, zero, SCALE, has_red_flag=True)
    assert total == 4.0


def test_level_boundaries():
    for total, level in [(2.99, 1), (3, 2), (6.99, 2), (7, 3), (10.99, 3), (11, 4)]:
        assert rm.level_for(total, SCALE) == level


def test_why_top_three_with_numbers_and_quotes():
    p = {"incidents_30": 3, "incidents_prev_30": 0, "repeated_types": {"violence": 3}}
    model = {"severity": {"score": 3, "quotes": ["דחף ילד במדרגות"]}, "role": {"score": 1, "quotes": ["יזם"]},
             "red_flag_signs": {"score": 0, "quotes": []}, "protective_factors": {"score": 2, "quotes": ["הורים"]}}
    w = rm.why({"frequency": 3, "trend": 3}, model, p, SCALE)
    assert [x["dimension"] for x in w] == ["severity", "frequency", "trend"]
    assert w[0]["text"] == "דחף ילד במדרגות"
    assert "3" in w[1]["text"] and "30" in w[1]["text"]
    assert "0" in w[2]["text"]


def test_one_incident_no_history_is_level_1():
    p = rm.patterns({"incidents": [entry(2)]}, NOW)
    zero = {k: {"score": 0} for k in ("severity", "role", "red_flag_signs", "protective_factors")}
    assert rm.score(rm.code_scores(p), zero, SCALE, has_red_flag=False)[1] == 1


def test_witness_entries_do_not_count():
    p = rm.patterns({"incidents": [entry(2, role="witness"), entry(3, role="witness"), entry(4, role="initiator")]}, NOW)
    assert p["incidents_30"] == 1 and p["witness_30"] == 2


def test_red_flags_counted_in_90_days_only():
    p = rm.patterns({"incidents": [entry(200, red_flag=True), entry(10)]}, NOW)
    assert p["red_flags"] == 0
    p2 = rm.patterns({"incidents": [entry(20, red_flag=True)]}, NOW)
    assert p2["red_flags"] == 1 and p2["last_red_flag"].startswith("2026-11-19")


def test_red_flag_floor_is_visible_and_explained():
    zero = {k: {"score": 0, "quotes": [], "unsupported": True}
            for k in ("severity", "role", "red_flag_signs", "protective_factors")}
    eff = rm.effective(zero, SCALE, has_red_flag=True)
    assert eff["red_flag_signs"]["score"] == 2 and eff["red_flag_signs"]["source"] == "red_flag_rule"
    p = {"incidents_30": 0, "incidents_prev_30": 0, "repeated_types": {}, "last_red_flag": "2026-11-19T00:00:00+00:00"}
    w = rm.why({"frequency": 0, "trend": 0}, zero, p, SCALE, has_red_flag=True)
    assert w[0]["dimension"] == "red_flag_signs" and "19/11/2026" in w[0]["text"]


def test_repeated_types_use_90_day_window():
    p = rm.patterns({"incidents": [entry(200), entry(210), entry(5, ("threat",)), entry(6, ("threat",))]}, NOW)
    assert p["repeated_types"] == {"threat": 2}


def test_witness_falls_back_to_inferred():
    old = {**entry(2), "my_role": None, "inferred_role": "witness"}
    p = rm.patterns({"incidents": [old]}, NOW)
    assert p["incidents_30"] == 0 and p["witness_30"] == 1
