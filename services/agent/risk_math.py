"""Risk scoring in code: patterns from the file, quote checks, the weighted score, and "why flagged".
The model only rates what needs reading the text; everything here is deterministic and tested."""
import re
from collections import Counter
from datetime import datetime, timedelta

CODE_DIMS = ("frequency", "trend")
MODEL_DIMS = ("severity", "role", "red_flag_signs", "protective_factors")
TYPE_LABELS = {"violence": "אלימות", "harassment": "הטרדה", "threat": "איום", "verbal_abuse": "אלימות מילולית",
               "self_harm_concern": "חשש לפגיעה עצמית", "other": "אחר"}


def _when(e: dict) -> datetime:
    return datetime.fromisoformat(e["occurred_at"].replace("Z", "+00:00"))


def patterns(file: dict, now: datetime) -> dict:
    """Counts behind the frequency and trend scores. Only incidents the student was part of count: entries
    where they were a witness (as the staff marked it, or as the model guessed on older rows) are listed apart.
    Red flags count for 90 days."""
    role = lambda e: e.get("my_role") or e.get("inferred_role")  # noqa: E731
    entries = file["incidents"]
    in_days = lambda e, a, b: now - timedelta(days=b) <= _when(e) < now - timedelta(days=a)  # noqa: E731
    incidents = [e for e in entries if e.get("kind", "incident") == "incident"]
    involved = [e for e in incidents if role(e) != "witness"]
    recent_types = Counter(t for e in involved if in_days(e, 0, 90) for t in e["types"])
    flags = sorted((e for e in entries if e.get("red_flag") and in_days(e, 0, 90)), key=_when)
    return {
        "incidents_30": sum(in_days(e, 0, 30) for e in involved),
        "incidents_prev_30": sum(in_days(e, 30, 60) for e in involved),
        "incidents_90": sum(in_days(e, 0, 90) for e in involved),
        "witness_30": sum(in_days(e, 0, 30) for e in incidents if role(e) == "witness"),
        "repeated_types": {t: n for t, n in recent_types.items() if n >= 2},
        "red_flags": len(flags),
        "last_red_flag": flags[-1]["occurred_at"] if flags else None,
        "sessions_30": sum(in_days(e, 0, 30) for e in entries if e.get("kind") == "session"),
    }


def code_scores(p: dict) -> dict:
    now, prev = p["incidents_30"], p["incidents_prev_30"]
    rise = now - prev
    # One incident with no history is not a trend: a rise counts only on top of earlier incidents or 2+ now.
    real_rise = prev > 0 or now >= 2
    trend = 3 if rise >= 2 else 2 if (rise == 1 and real_rise) else 1 if (rise == 0 and now > 0) else 0
    return {"frequency": min(now, 3), "trend": trend}


def _squash(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


# What the personal background may support. How serious the acts were and the student's part come from entries only.
BACKGROUND_DIMS = ("red_flag_signs", "protective_factors")


def check_quotes(dims: dict, text: str, background: str = "") -> dict:
    entries, known = _squash(text), _squash(background)
    out = {}
    for d in MODEL_DIMS:
        raw = dims.get(d) if isinstance(dims.get(d), dict) else {}
        try:
            score = max(0, min(3, int(raw.get("score", 0))))
        except (TypeError, ValueError):
            score = 0
        quotes = [q for q in raw.get("quotes") or [] if isinstance(q, str) and q.strip()
                  and (_squash(q) in entries or (d in BACKGROUND_DIMS and _squash(q) in known))]
        unsupported = not quotes
        out[d] = {"score": 0 if unsupported else score, "quotes": quotes, "unsupported": unsupported}
    return out


def level_for(total: float, scale: dict) -> int:
    return 1 + sum(total >= t for t in scale["thresholds"])


def effective(model: dict, scale: dict, has_red_flag: bool) -> dict:
    """The model dimensions as scored: a red-flag entry in the last 90 days lifts red_flag_signs to the floor,
    and the stored dimension says so (source red_flag_rule), so what reviewers see is what was counted."""
    out = {d: dict(model[d]) for d in MODEL_DIMS}
    floor = scale["red_flag_floor"]
    if has_red_flag and out["red_flag_signs"]["score"] < floor:
        out["red_flag_signs"].update(score=floor, source="red_flag_rule")
    return out


def _model_scores(model: dict, scale: dict, has_red_flag: bool) -> dict:
    return {d: v["score"] for d, v in effective(model, scale, has_red_flag).items()}


def score(code: dict, model: dict, scale: dict, has_red_flag: bool) -> tuple[float, int, bool]:
    w = scale["weights"]
    s = {**code, **_model_scores(model, scale, has_red_flag)}
    total = round(max(0.0, sum(w[d] * s[d] for d in w)), 2)
    level = level_for(total, scale)
    if s["red_flag_signs"] >= scale["escalate_red_flag_score"]:
        # A clear danger to the student or to others (a plan, an attempt, or a pattern of warning signs across
        # the file) is the top level, however few incidents the file has: routine sessions alone add little.
        level = max(scale["levels"])
    escalate = level >= scale["escalate_level"] or s["red_flag_signs"] >= scale["escalate_red_flag_score"]
    return total, level, escalate


def why(code: dict, model: dict, p: dict, scale: dict, has_red_flag: bool = False) -> list[dict]:
    w = scale["weights"]
    s = {**code, **_model_scores(model, scale, has_red_flag)}
    contrib = [(d, w[d] * s[d]) for d in (*CODE_DIMS, *MODEL_DIMS) if w[d] > 0 and s[d] > 0]
    contrib.sort(key=lambda x: -x[1])
    out = []
    for d, _ in contrib[:3]:
        if d == "frequency":
            rep = ", ".join(f"{TYPE_LABELS.get(t, t)} ×{n}" for t, n in p.get("repeated_types", {}).items())
            text = (f"{p['incidents_30']} אירועים חריגים ב-30 הימים האחרונים שבהם היה מעורב (לא כעד)"
                    + (f"; חוזרים ב-90 יום: {rep}" if rep else ""))
        elif d == "trend":
            text = (f"{p['incidents_30']} אירועים ב-30 הימים האחרונים, לעומת {p['incidents_prev_30']} "
                    f"ב-30 הימים שלפניהם")
        else:
            quotes = model[d].get("quotes") or []
            if quotes:
                text = quotes[0]
            else:
                when = p.get("last_red_flag")
                text = f"דגל אדום ברשומה מ-{_when({'occurred_at': when}).strftime('%d/%m/%Y')}" if when else "דגל אדום בתיק"
        out.append({"dimension": d, "text": text})
    return out
