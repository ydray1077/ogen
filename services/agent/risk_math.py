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
    entries = file["incidents"]
    incidents = [e for e in entries if e.get("kind", "incident") == "incident"]
    in_days = lambda e, a, b: now - timedelta(days=b) <= _when(e) < now - timedelta(days=a)  # noqa: E731
    types = Counter(t for e in incidents for t in e["types"])
    return {
        "incidents_30": sum(in_days(e, 0, 30) for e in incidents),
        "incidents_prev_30": sum(in_days(e, 30, 60) for e in incidents),
        "incidents_90": sum(in_days(e, 0, 90) for e in incidents),
        "repeated_types": {t: n for t, n in types.items() if n >= 2},
        "red_flags": sum(1 for e in entries if e.get("red_flag")),
        "sessions_30": sum(in_days(e, 0, 30) for e in entries if e.get("kind") == "session"),
    }


def code_scores(p: dict) -> dict:
    now, prev = p["incidents_30"], p["incidents_prev_30"]
    rise = now - prev
    trend = 3 if rise >= 2 else 2 if rise == 1 else 1 if (rise == 0 and now > 0) else 0
    return {"frequency": min(now, 3), "trend": trend}


def _squash(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def check_quotes(dims: dict, text: str) -> dict:
    flat = _squash(text)
    out = {}
    for d in MODEL_DIMS:
        raw = dims.get(d) if isinstance(dims.get(d), dict) else {}
        try:
            score = max(0, min(3, int(raw.get("score", 0))))
        except (TypeError, ValueError):
            score = 0
        quotes = [q for q in raw.get("quotes") or [] if isinstance(q, str) and q.strip() and _squash(q) in flat]
        unsupported = not quotes
        out[d] = {"score": 0 if unsupported else score, "quotes": quotes, "unsupported": unsupported}
    return out


def level_for(total: float, scale: dict) -> int:
    return 1 + sum(total >= t for t in scale["thresholds"])


def _model_scores(model: dict, scale: dict, has_red_flag: bool) -> dict:
    s = {d: model[d]["score"] for d in MODEL_DIMS}
    if has_red_flag:
        s["red_flag_signs"] = max(s["red_flag_signs"], scale["red_flag_floor"])
    return s


def score(code: dict, model: dict, scale: dict, has_red_flag: bool) -> tuple[float, int, bool]:
    w = scale["weights"]
    s = {**code, **_model_scores(model, scale, has_red_flag)}
    total = round(max(0.0, sum(w[d] * s[d] for d in w)), 2)
    level = level_for(total, scale)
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
            text = f"{p['incidents_30']} אירועים חריגים ב-30 הימים האחרונים" + (f" ({rep})" if rep else "")
        elif d == "trend":
            text = (f"{p['incidents_30']} אירועים ב-30 הימים האחרונים, לעומת {p['incidents_prev_30']} "
                    f"ב-30 הימים שלפניהם")
        else:
            quotes = model[d].get("quotes") or []
            text = quotes[0] if quotes else "דגל אדום בתיק"
        out.append({"dimension": d, "text": text})
    return out
