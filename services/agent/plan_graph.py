"""Action plan: load → anonymize → analyze, and alongside it choose the circular sections that apply → read them whole
→ duties → order → recommend → edit (Hebrew; duties edited alongside recommend) → verify → save."""
import json
import re
from typing import Any, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph

import ordering
import sections
import skills_info
from anonymize import TYPE_LABELS, anonymize_file
from errors import ApiError
from verify import check, check_conflicts, check_recommended, check_school, drop_superseded

ALL_TYPES = tuple(TYPE_LABELS)   # violence, harassment, threat, verbal_abuse, self_harm_concern, other

K_PSYCH = 3
K_REG = 4
MAX_CONCERNS = 4
PLAN_RULES = "background-plan.md"
HATS = ("authoritative", "responsible", "therapeutic")


class State(TypedDict, total=False):
    """Everything one plan run reads is kept here, so later steps never fetch it again from records or
    knowledge (the "cache" within a run)."""
    student_id: int
    file: dict
    types: list[str]
    grade: str
    text: str
    background: str   # personal background, anonymized; empty when staff wrote none
    aliases: dict
    summary: str
    concerns: list[dict]
    event: str        # one sentence: who, what, to whom, how serious, where
    chosen: list[int] # the circular sections that apply to the event
    sections: list[dict]  # those sections, whole
    circ: dict        # their chunks by id
    psych: dict
    regs: dict        # school regulations given to the model (empty when the school uploaded none)
    duties: list[dict]
    dropped: int      # duties the ordering step found not to apply
    conflicts: list
    school: list          # lines from the school regulations (their own step; empty without regulations)
    school_found: list    # conflicts the model reported, before the code checks them
    school_conflicts: list
    recs: list[dict]
    rec: dict
    kept: list[dict]
    removed: int
    plan: dict


def text_of(content) -> str:
    """Model output as text: a plain string, or the text blocks of a block list (skipping reasoning blocks)."""
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type", "text") == "text")


def restore_names(text: str, aliases: dict[str, str]) -> str:
    """Aliases back to names for staff. Matched by the alias letter, whatever gender form the model used
    ("תלמיד א'" for "תלמידה א'"). A letter the file never gave becomes "תלמיד אחר", so staff are never
    pointed at the wrong child."""
    by_letter = {a.rstrip("'")[-1]: name for a, name in aliases.items()}
    text = re.sub(r"תלמיד(?:ה|/ה)? ([\u05D0-\u05EA])'", lambda m: by_letter.get(m.group(1), "תלמיד אחר"), text)
    text = re.sub(r"אדם \d+", lambda m: aliases.get(m.group(0), m.group(0)), text)   # found by the name finder
    # The model sometimes shortens the alias to the bare letter ("א' אמרה"). Not after words where a letter is
    # a section, class or grade ("סעיף א'", "כיתה ב'").
    return re.sub(r"(?<![\u05D0-\u05EA'])(?<!סעיף )(?<!כיתה )(?<!שכבה )(?<!פרק )(?<!נספח )([\u05D0-\u05EA])'"
                  r"(?![\u05D0-\u05EA])", lambda m: by_letter.get(m.group(1), m.group(0)), text)


_TAG = re.compile(r"</?\s*(?:file|background)\s*>", re.IGNORECASE)


def _fence(text: str) -> str:
    """Text written by staff is data. Strip anything that could close or reopen a fence, also when removing one
    tag joins the pieces of another."""
    while _TAG.search(text):
        text = _TAG.sub("", text)
    return text


def background_block(background: str) -> str:
    """The personal background as the model reads it, before the entries. Nothing when staff wrote none."""
    return f"רקע אישי:\n<background>\n{_fence(background)}\n</background>\n\n" if background else ""


def with_background(prompt: str, background: str, rules: str) -> str:
    """A prompt, with the rules for reading the background only when there is one."""
    return f"{prompt}\n\n{skills_info.read(rules).strip()}" if background else prompt


def _text_of(line: dict) -> bool:
    return isinstance(line.get("text"), str) and bool(line["text"].strip())


def _parse(raw: str, key: str = "lines") -> list:
    start, end = raw.index("{"), raw.rindex("}") + 1
    data = json.loads(raw[start:end])
    value = data[key]
    if not isinstance(value, list):
        raise ValueError(f"{key} is not a list")
    return value


def _parse_duties(raw: str) -> dict:
    data = _parse_obj(raw)
    if not isinstance(data["lines"], list):
        raise ValueError("lines is not a list")
    return data


def _parse_obj(raw: str) -> dict:
    data = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
    if not isinstance(data, dict):
        raise ValueError("not an object")
    return data


MAX_REC_LINES, MAX_REC_CHARS = 4, 380  # ~4 lines on screen (~55 words)


def _parse_recommend(raw: str) -> dict:
    data = _parse_obj(raw)
    drafts, rec = data.get("drafts", []), data["recommendation"]
    text = str(rec.get("text") or "").strip()
    if not isinstance(drafts, list) or not text:
        raise ValueError("drafts must be a list and the recommendation needs text")
    if text.count("\n") >= MAX_REC_LINES or len(text) > MAX_REC_CHARS:
        raise ValueError(f"the recommendation must be at most {MAX_REC_LINES} lines / {MAX_REC_CHARS} characters — "
                         "shorten it")
    return {"drafts": drafts, "recommendation": {**rec, "text": text}}


ALIAS = re.compile(r"תלמיד(?:ה|/ה)? [\u05D0-\u05EA]'")


def _edit_ok(old: str, new, rec: bool = False) -> bool:
    """A language edit is kept only if it still names the same children, did not grow into new content, and
    (for the recommendation) still fits the screen."""
    if not isinstance(new, str) or not new.strip() or set(ALIAS.findall(old)) != set(ALIAS.findall(new)):
        return False
    if len(new) > len(old) * 1.5 + 40:
        return False
    return not rec or (new.count("\n") < MAX_REC_LINES and len(new.strip()) <= MAX_REC_CHARS)


def _sources(chunks: list[dict]) -> str:
    """Sections for the model, newest circular first (stable within a date), each with its in-force date: when two
    circulars overlap or contradict, the newer one is the one to follow."""
    chunks = sorted(chunks, key=lambda c: c.get("effective_date") or "", reverse=True)
    out = []
    for c in chunks:
        collection = c.get("collection", "circulars")
        where = (f"חוזר מנכ\"ל {c['circular_number']}{sections.in_force(c.get('effective_date'))}, {c['circular_title']}, סעיף {c['section']} {c['section_title']}"
                 if collection == "circulars"
                 else f"תקנון בית הספר, סעיף {c['section']}" if collection == "regulations"
                 else f"{c.get('publisher', '')} — {c['circular_title']}, {c['section']}")
        out.append(f"[{c['chunk_id']}] ({where})\n{c['text']}")
    return "\n\n".join(out) or "(לא נמצאו קטעים)"


def _grade(class_name: str | None) -> str:
    """'ח1' → 'ח' (grade only, not the class): the model needs the developmental stage, not who the child is."""
    letters = "".join(ch for ch in (class_name or "") if "\u05D0" <= ch <= "\u05EA")
    return letters or "לא ידועה"


def build(llm, records, knowledge, model_name: str = "", callbacks: list | None = None):
    def ask(messages, run_name: str, parse):
        config = {"callbacks": callbacks or [], "run_name": run_name,
                  "metadata": {"student_alias": "תלמיד א'", "skill_version": skills_info.version()}}

        def once(msgs) -> str:
            try:
                return text_of(llm.invoke(msgs, config=config).content)
            except ApiError:
                raise
            except Exception as e:  # Bedrock: throttling, timeout, validation
                raise ApiError(502, "AI_UNAVAILABLE", "The model did not answer") from e

        raw = once(messages)
        try:
            return parse(raw)
        except (ValueError, KeyError, TypeError) as e:
            raw = once(messages + [HumanMessage(f"התשובה הקודמת לא הייתה JSON תקין ({e}). החזר JSON בלבד בפורמט שהוגדר.")])
            try:
                return parse(raw)
            except (ValueError, KeyError, TypeError) as e2:
                raise ApiError(502, "AI_UNAVAILABLE", "The model did not return a valid answer") from e2

    def shared(s: State) -> SystemMessage:
        """The part every step after analysis shares — identical text, so Bedrock serves it from its prompt cache."""
        text = (f"{with_background(skills_info.read('plan-prompt.md'), s['background'], PLAN_RULES)}\n\nסיכום המקרה: {s['summary']}\nהאירוע: {s['event']}\nשכבה: {s['grade']}\n\n"
                f"{background_block(s['background'])}התיק:\n<file>\n{_fence(s['text'])}\n</file>")
        return SystemMessage(content=[{"type": "text", "text": text}, {"cachePoint": {"type": "default"}}])

    def load(s: State) -> State:
        f = records.file(s["student_id"])
        if not f["incidents"]:
            raise ApiError(409, "NOTHING_TO_PLAN", "Nothing logged for this student")
        incidents = [i for i in f["incidents"] if i.get("kind", "incident") == "incident"]
        # A file of routine sessions only (a pattern the risk assessment found across them) has no incident types:
        # the analysis step names the type of each concern, and those become the file's types.
        types = sorted({t for i in incidents for t in i["types"]})
        return {"file": f, "types": types, "grade": _grade(f["student"].get("class_name"))}

    def anon(s: State) -> State:
        background, text, aliases = anonymize_file(s["file"], records.students(), records.staff_names(), with_steps=True)
        return {"background": background, "text": text, "aliases": aliases}

    def analyze(s: State) -> State:
        sessions_only = not s["types"]
        kinds = (f"סוגי האירועים בתיק: {', '.join(s['types'])}" if not sessions_only else
                 "בתיק אין אירועים חריגים, רק שיחות שגרתיות עם היועצת. קרא אותן כמכלול: דפוס שחוזר בהן הוא סוגיה. "
                 f"לכל סוגיה בחר type מתוך: {', '.join(ALL_TYPES)}.")
        human = f"{kinds}\n\n{background_block(s['background'])}התיק:\n<file>\n{_fence(s['text'])}\n</file>"
        data = ask([SystemMessage(with_background(skills_info.read("plan-analyze.md"), s["background"], PLAN_RULES)), HumanMessage(human)], "plan-analyze", _parse_obj)
        allowed = (set(s["types"]) | {"other"}) if not sessions_only else set(ALL_TYPES)
        fallback = s["types"][0] if s["types"] else "other"
        concerns = []
        for c in (data.get("concerns") or [])[:MAX_CONCERNS]:
            if not isinstance(c, dict) or not str(c.get("query") or "").strip():
                continue
            t = c.get("type") if c.get("type") in allowed else fallback
            concerns.append({"title": str(c.get("title") or ""), "type": t, "query": str(c["query"])[:300],
                             "handled": c.get("handled") is True})
        if not concerns:  # the model found nothing: one concern per incident type, asked with the latest entry
            latest = s["text"].split("\n")[0]
            concerns = [{"title": TYPE_LABELS.get(t, t), "type": t, "query": f"{TYPE_LABELS.get(t, t)}: {latest}"[:300]}
                        for t in (s["types"] or [fallback])]
        out = {"summary": str(data.get("summary") or ""), "concerns": concerns}
        if sessions_only:
            out["types"] = sorted({c["type"] for c in concerns})
        return out

    def select(s: State) -> State:
        """Which circular sections apply: the model reads the table of contents next to the event, so a section for
        other students or a graver event is left out before anything is read. Runs alongside analyze."""
        outline = knowledge.sections()
        system = SystemMessage(content=[  # the same for every student, so Bedrock serves it from its prompt cache
            {"type": "text", "text": f"{skills_info.read('plan-prompt.md')}\n\nתוכן העניינים של חוזרי המנכ\"ל:\n{sections.contents(outline)}"},
            {"cachePoint": {"type": "default"}}])
        human = (f"{with_background(skills_info.read('plan-select.md'), s['background'], PLAN_RULES)}\n\nשכבה: {s['grade']}\n\n"
                 f"{background_block(s['background'])}התיק:\n<file>\n{_fence(s['text'])}\n</file>")

        def parse(raw: str) -> State:
            data = _parse_obj(raw)
            return {"event": str(data.get("event") or ""), "chosen": sections.choose(data["sections"], outline)}
        return ask([system, HumanMessage(human)], "plan-select", parse)

    def retrieve(s: State) -> State:
        whole = knowledge.sections(s["chosen"]) if s["chosen"] else []
        psych: dict = {}
        for c in s["concerns"]:
            for hit in knowledge.search(c["query"], [], K_PSYCH, collection="psychology"):
                psych.setdefault(hit["chunk_id"], hit)
        regs: dict = {}
        info = knowledge.regulations()
        if info and info["mode"] == "full":    # short: every section goes into the prompt
            regs = {sec["chunk_id"]: sec for sec in info.get("sections") or []}
        elif info:                             # long: only what each concern finds
            for c in s["concerns"]:
                for hit in knowledge.search(c["query"], [], K_REG, collection="regulations"):
                    regs.setdefault(hit["chunk_id"], hit)
        return {"sections": whole, "circ": {c["chunk_id"]: c for sec in whole for c in sec["chunks"]},
                "psych": psych, "regs": regs}

    def duties(s: State) -> State:
        if not s["circ"]:      # no circular section applies: there is nothing a duty could rest on
            return {"duties": [], "conflicts": []}
        concerns = "\n".join(f"סוגיה: {c['title']}{' (טופלה: נרשמו צעדים)' if c.get('handled') else ''}" for c in s["concerns"])
        human = f"{skills_info.read('plan-duties.md')}\n\nהסוגיות:\n{concerns}\n\nהסעיפים:\n{sections.whole(s['sections'])}"
        data = ask([shared(s), HumanMessage(human)], "plan-duties", _parse_duties)
        return {"duties": data["lines"], "conflicts": data.get("conflicts") or []}

    def order(s: State) -> State:
        """What comes first. Also a second look at each duty against the passage it rests on: one that is meant for
        another situation is dropped. If the step fails, the duties stay as they were written."""
        lines = [d for d in s["duties"] if isinstance(d, dict) and _text_of(d)]
        if not lines:
            return {"duties": lines, "dropped": 0}

        def step(i: int, d: dict) -> str:
            c = s["circ"].get(d["chunk_id"]) if type(d.get("chunk_id")) is int else None  # noqa: E721
            basis = " ".join(b for b in d.get("basis") or [] if isinstance(b, str)) if isinstance(d.get("basis"), list) else ""
            source = f"חוזר {c['circular_number']}, סעיף {c['section']} {c['section_title']}. {basis}" if c else "לא ידוע"
            return f"m{i} ({d.get('kind')}): {d['text']}\n  מקור: {source}"
        human = f"{skills_info.read('plan-order.md')}\n\nהצעדים:\n" + "\n".join(step(i, d) for i, d in enumerate(lines))
        try:
            ordered, dropped = ask([shared(s), HumanMessage(human)], "plan-order", lambda raw: ordering.arrange(lines, _parse_obj(raw)))
        except ApiError:
            return {"duties": lines, "dropped": 0}
        return {"duties": ordered, "dropped": dropped}

    def school(s: State) -> State:
        """The school regulations, in a step of their own after the circular duties: they can only add to the
        duties, never change or crowd them out. Runs alongside recommend; no regulations, no model call."""
        if not s.get("regs"):
            return {"school": [], "school_found": []}
        agreed = "\n".join(f"- {d.get('kind')} [{d.get('chunk_id')}]: {d.get('text')}" for d in s["duties"]
                            if isinstance(d, dict))
        human = (f"{skills_info.read('plan-school.md')}\n\nצעדים שכבר נקבעו לפי חוזרי המנכ\"ל:\n{agreed or '(אין)'}\n\n"
                 f"סעיפים מחוזרי המנכ\"ל:\n{_sources(list(s['circ'].values()))}\n\n"
                 f"סעיפי תקנון בית הספר:\n{_sources(sorted(s['regs'].values(), key=lambda c: c['chunk_id']))}")
        data = ask([shared(s), HumanMessage(human)], "plan-school", _parse_duties)
        lines = [d for d in data["lines"] if isinstance(d, dict)]
        texts = {f"s{i}": d["text"] for i, d in enumerate(lines) if _text_of(d)}
        return {"school": _polished(lines, "s", polish(texts)), "school_found": data.get("school_conflicts") or []}

    def recommend(s: State) -> State:
        # Only the passages the duties rest on: the rest of a whole section may be meant for another situation.
        ids = {d.get("chunk_id") for d in s["duties"] if isinstance(d, dict) and type(d.get("chunk_id")) is int}  # noqa: E721
        cited = [c for i, c in s["circ"].items() if i in ids]
        agreed = "\n".join(f"- {d.get('kind')}: {d.get('text')}" for d in s["duties"] if isinstance(d, dict))
        human = (f"{skills_info.read('plan-recommend.md')}\n\nצעדי חובה ואיסור שכבר נקבעו:\n{agreed or '(אין)'}\n\n"
                 f"קטעים ממקורות מקצועיים:\n{_sources(list(s['psych'].values()))}\n\n"
                 f"קטעים מחוזרי המנכ\"ל (אפשר להישען גם עליהם):\n{_sources(cited)}")
        if s.get("regs"):
            human += ("\n\nסעיפי תקנון בית הספר (משלימים בלבד: חוזר המנכ\"ל גובר עליהם; אל תמליץ על מה שסותר חוזר):\n"
                      f"{_sources(sorted(s['regs'].values(), key=lambda c: c['chunk_id']))}")
        out = ask([shared(s), HumanMessage(human)], "plan-recommend", _parse_recommend)
        return {"recs": out["drafts"], "rec": out["recommendation"]}

    def polish(texts: dict[str, str]) -> dict[str, str]:
        """Language edit with the installed hebrew-content-writer skill, on anonymized text. Returns only the texts
        it changed that pass the guards; if the edit fails, nothing changes — it never blocks a plan."""
        if not texts:
            return {}
        system = SystemMessage(content=[{"type": "text", "text": skills_info.hebrew_writer()},
                                        {"type": "text", "text": skills_info.read("plan-edit.md")},
                                        {"cachePoint": {"type": "default"}}])
        human = HumanMessage(json.dumps(texts, ensure_ascii=False, indent=1))
        try:
            edited = ask([system, human], "plan-edit", lambda raw: dict(_parse_obj(raw)["texts"]))
        except ApiError:
            return {}
        return {k: v.strip() for k, v in edited.items()
                if k in texts and v != texts[k] and _edit_ok(texts[k], v, rec=k == "rec")}

    def _polished(lines: list, prefix: str, edited: dict) -> list:
        return [{**d, "text": edited[f"{prefix}{i}"]} if f"{prefix}{i}" in edited else d for i, d in enumerate(lines)]

    def edit_duties(s: State) -> State:
        """Runs alongside recommend, so the edit adds little to the plan's time."""
        texts = {f"m{i}": d["text"] for i, d in enumerate(s["duties"]) if isinstance(d, dict) and _text_of(d)}
        return {"duties": _polished(s["duties"], "m", polish(texts))}

    def edit_recs(s: State) -> State:
        texts = {f"d{i}": d["text"] for i, d in enumerate(s["recs"]) if isinstance(d, dict) and _text_of(d)}
        texts["rec"] = s["rec"]["text"]
        edited = polish(texts)
        rec = {**s["rec"], "text": edited["rec"]} if "rec" in edited else s["rec"]
        return {"recs": _polished(s["recs"], "d", edited), "rec": rec}

    def verify_node(s: State) -> State:
        regs = s.get("regs") or {}
        duties, superseded = drop_superseded(s["duties"], s.get("conflicts"), s["circ"])
        kept, removed = check(duties, s["circ"], kinds=("must", "must_not"))
        removed += superseded + s.get("dropped", 0)
        conflicts = check_conflicts(s.get("school_found"), regs, s["circ"])
        for c in conflicts:
            c["note"] = restore_names(c["note"], s["aliases"])[:400]
        overridden = {c["school"]["chunk_id"] for c in conflicts}   # the circular prevails: never cite these
        school_kept, removed_s = check_school(s.get("school") or [], regs, overridden)
        removed += removed_s
        kept += school_kept
        pool = {**s["circ"], **s["psych"], **{i: c for i, c in regs.items() if i not in overridden}}
        recs, removed_r = check_recommended(s["recs"], pool, HATS)
        for d in recs:
            d["kind"] = "draft"
        raw = s["rec"]
        ids = [i for i in dict.fromkeys(raw.get("chunk_ids") or []) if type(i) is int and i in pool]  # noqa: E721
        recommendation = {
            "text": restore_names(raw["text"], s["aliases"]),
            "hats": [h for h in dict.fromkeys(raw.get("hats") or []) if h in HATS],
            "sources": [{"chunk_id": i, "quote": pool[i]["text"], "circular_number": pool[i]["circular_number"],
                         "circular_title": pool[i]["circular_title"], "section": pool[i]["section"],
                         "section_title": pool[i]["section_title"],
                         "collection": pool[i].get("collection", "circulars"),
                         "publisher": pool[i].get("publisher", ""),
                         "effective_date": pool[i].get("effective_date")} for i in ids]}
        by_date: dict[str, dict] = {}
        for e in sorted(s["file"]["incidents"], key=lambda e: e["occurred_at"]):
            by_date[e["occurred_at"][:10]] = {"date": e["occurred_at"][:10], "kind": e.get("kind", "incident"),
                                              "types": e["types"]}
        lines = kept + recs
        for line in lines:
            line["text"] = restore_names(line["text"], s["aliases"])
            line["entry"] = by_date.get((line.get("entry") or "")[:10])
        return {"kept": lines, "removed": removed + removed_r, "rec": recommendation, "school_conflicts": conflicts}

    def save(s: State) -> State:
        counts = knowledge.coverage(s["types"])  # the whole corpus, not just what this run retrieved
        plan = {"lines": s["kept"], "recommendation": s["rec"], "removed_lines": s["removed"],
                "not_found_types": [t for t in s["types"] if not counts.get(t)],
                "school_conflicts": s.get("school_conflicts") or [],
                "skill_version": skills_info.version(), "model": model_name or "unknown"}
        return {"plan": records.save_plan(s["student_id"], plan)}

    g = StateGraph(State)
    for name, fn in [("load", load), ("anonymize", anon), ("analyze", analyze), ("select", select), ("retrieve", retrieve),
                     ("duties", duties), ("order", order), ("recommend", recommend), ("edit_recs", edit_recs),
                     ("edit_duties", edit_duties), ("school", school), ("verify", verify_node), ("save", save)]:
        g.add_node(name, fn)
    g.set_entry_point("load")
    for a, b in [("load", "anonymize"), ("anonymize", "analyze"), ("anonymize", "select"),     # analyze and select together
                 (["analyze", "select"], "retrieve"), ("retrieve", "duties"), ("duties", "order"),
                 ("order", "recommend"), ("order", "edit_duties"), ("order", "school"),        # these three together
                 ("recommend", "edit_recs"), (["edit_duties", "edit_recs", "school"], "verify"),
                 ("verify", "save"), ("save", END)]:
        g.add_edge(a, b)
    return g.compile()


def run(graph, student_id: int, config: dict[str, Any] | None = None) -> dict:
    return graph.invoke({"student_id": student_id}, config=config or {})["plan"]
