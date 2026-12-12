"""A synthetic school year for the demo: 150 students in six classes, 75 of them with files.

All people and events are fictitious. The stories are in demo_school.yaml.

    python demo_school.py load                 # write students, entries, steps (once; later runs add only new scenarios)
    python demo_school.py assess URL TOKEN     # run the risk agent on each file's latest entry, a few at a time
    python demo_school.py review URL TOKEN     # confirm the agent's level for files quiet since REVIEW_BEFORE

Entries are written straight to the database with their real dates, because the API stamps "now". Only each
student's latest assessment is left for the agent: it judges the whole file, so the older ones would be
superseded anyway. The agent runs later through the retry endpoint, a few at a time, so none waits long
enough to be marked stuck.
"""
import json
import random
import re
import sys
import time
import urllib.request
from datetime import UTC, date, datetime, timedelta
from datetime import time as dtime
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

import incidents
import models
import red_flags

TZ = ZoneInfo("Asia/Jerusalem")
FIRST_DAY, LAST_DAY = date(2026, 9, 1), date(2026, 12, 3)      # Hanukkah break starts after Dec 3
NO_SCHOOL = [(date(2026, 9, 11), date(2026, 9, 13)),            # Rosh Hashana
             (date(2026, 9, 20), date(2026, 10, 4))]            # Yom Kippur through Sukkot
CLASSES = ["ז1", "ז2", "ח1", "ח2", "ט1", "ט2"]
CLASS_SIZE, FILES = 25, 82
FIRST_LOAD = 63      # scenarios in the yaml when the first schools were loaded, before the list kept their ids
REVIEW_BEFORE = date(2026, 11, 26)      # files with nothing newer are reviewed; newer ones wait in the queue
META_KEY = "demo_school"
STAFF = {"principal": "principal@ogen.demo", "vice": "vice@ogen.demo",
         "counselor": "counselor@ogen.demo", "coordinator": "coordinator@ogen.demo"}

# Every first name is used once in the school, so the anonymizer can tell students apart by first name.
# Staff first names and surnames are left out for the same reason.
MALE = ["אריאל", "איתמר", "יהונתן", "יונתן", "ליאור", "נדב", "עידו", "רועי", "תומר", "אלעד", "אופיר", "יאיר", "משה", "אהרון", "שגיא", "ניר", "עומרי", "ינאי", "אוריה", "אביתר", "אדיר", "אלחנן", "בניה", "גלעד", "דביר", "ידידיה", "יגל", "ירין", "כפיר", "מיכאל", "נתנאל", "עילאי", "קורן", "שמואל", "אחיה", "גבריאל", "יהב", "יותם", "לירן", "אלישע", "נחשון", "עזרא", "יחיאל", "רפאל", "ביניאם", "הראל", "דניאל", "יעקב", "יצחק", "אליעזר", "איתן", "אלקנה", "אמיתי", "בועז", "גדעון", "חנן", "טוביה", "יואל", "מאיר", "מנחם", "נריה", "פנחס", "ראובן", "שילה", "שמעון", "אביאל", "אוהד", "אלרואי", "יחזקאל"]
FEMALE = ["הילה", "עדי", "ליאן", "טליה", "אורין", "רותם", "ליבי", "אדל", "רומי", "מיקה", "הודיה", "יעלי", "יהלי", "ליהי", "נויה", "סיון", "תאיר", "אסתר", "רחל", "אודיה", "ליאל", "אלינור", "בתאל", "דורין", "הגר", "צופיה", "אביטל", "אורטל", "אלונה", "גילי", "דפנה", "הדסה", "חנה", "יפית", "כרמית", "לירון", "מוריה", "מרים", "נעמה", "צביה", "קרין", "רבקה", "רונה", "שולמית", "שירן", "אליאנה", "אנאל", "הילי", "ליבנת", "תהילה", "עדיה", "אורנה", "מירב", "אפרת", "יסכה", "אלישבע", "גליה", "תמנע", "אחינועם", "רינת", "עינת", "אילנית", "מיטל", "ליטל"]
# Surnames that are not also first names or everyday words.
SURNAMES = ["אוחיון", "אזולאי", "גבאי", "גולן", "חדד", "כץ", "נחום", "סויסה", "עמר", "קוזלוב", "רוזן", "שפירא", "אשכנזי", "בוזגלו", "גרינברג", "וקנין", "זילברמן", "יעקובי", "לנדאו", "מימון", "צדוק", "קליין", "רבינוביץ", "שטרן", "תורגמן", "ברגר", "אוזן", "פינטו", "גורדון", "ויס", "בירנבאום", "טייב", "אלמקייס", "בן", "שושן", "דיין", "חסון"]
ORIGIN_SURNAMES = {"ethiopian": ["טספאיה", "וורקו", "מנגיסטו", "אדמסו", "בלאי"],
                   "french": ["אטיאס", "בן חמו", "סבג", "זרביב"]}
_TOKEN = re.compile(r"\{([A-Z])(?:\.(f)|:([^|{}]*)\|([^|{}]*))?\}")


def load() -> list[dict]:
    return yaml.safe_load(Path(__file__).with_name("demo_school.yaml").read_text(encoding="utf-8"))["scenarios"]


def render(text: str, cast: dict) -> str:
    def sub(m: re.Match) -> str:
        st = cast[m.group(1)]
        if m.group(2):
            return st.name.split()[0]
        if m.group(3) is not None:
            return m.group(4) if st.gender == "female" else m.group(3)
        return st.name
    return _TOKEN.sub(sub, text)


def school_days() -> list[date]:
    out, d = [], FIRST_DAY
    while d <= LAST_DAY:
        if d.weekday() not in (4, 5) and not any(a <= d <= b for a, b in NO_SCHOOL):
            out.append(d)
        d += timedelta(days=1)
    return out


class _Kid:
    def __init__(self, name: str, gender: str, class_name: str):
        self.name, self.gender, self.class_name, self.row = name, gender, class_name, None


def _new_students(rng: random.Random, existing: dict[str, int]) -> list[_Kid]:
    males, females = MALE[:], FEMALE[:]
    rng.shuffle(males)
    rng.shuffle(females)
    n = sum(CLASS_SIZE - existing.get(c, 0) for c in CLASSES)
    genders = ["male", "female"] * (n // 2 + 1)
    rng.shuffle(genders)
    kids = []
    for c in CLASSES:
        for _ in range(CLASS_SIZE - existing.get(c, 0)):
            gender = genders.pop()
            first = (males if gender == "male" else females).pop()
            kids.append(_Kid(f"{first} {rng.choice(SURNAMES)}", gender, c))
    return kids


def _cast(rng: random.Random, scenarios: list[dict], kids: list[_Kid]) -> dict[str, dict[str, _Kid]]:
    """Students for each scenario's cast. A cast member with same_as is the student of an earlier scenario;
    the others of a scenario come from the same class unless their grade differs."""
    free = kids[:]
    rng.shuffle(free)
    out: dict[str, dict[str, _Kid]] = {}

    def take(want: dict, class_name: str | None) -> _Kid:
        def ok(k: _Kid) -> bool:
            return ((not want.get("gender") or k.gender == want["gender"])
                    and (not want.get("grade") or k.class_name[0] == want["grade"])
                    and (class_name is None or k.class_name == class_name))
        for k in free:
            if ok(k):
                free.remove(k)
                if want.get("names"):
                    k.name = f"{k.name.split()[0]} {rng.choice(ORIGIN_SURNAMES[want['names']])}"
                return k
        raise ValueError(f"no free student for {want} in {class_name}")

    for sc in scenarios:
        cast: dict[str, _Kid] = {}
        anchor = None
        for key, want in sc["cast"].items():
            if want.get("same_as"):
                sid, member = want["same_as"].split(".")
                cast[key] = out[sid][member]
                anchor = anchor or cast[key].class_name
        for key, want in sc["cast"].items():
            if key in cast:
                continue
            same = anchor if anchor and (not want.get("grade") or anchor[0] == want["grade"]) else None
            cast[key] = take(want, same)
            anchor = anchor or cast[key].class_name
        out[sc["id"]] = cast
    return out


def _without_files(session: Session) -> list[_Kid]:
    """Students already in the school who have no file yet, for scenarios added after the first load."""
    has_file = select(models.Participant.student_id)
    kids = []
    for st in session.scalars(select(models.Student).where(models.Student.id.not_in(has_file)).order_by(models.Student.id)):
        k = _Kid(st.name, st.gender, st.class_name)
        k.row = st
        kids.append(k)
    return kids


def _span(sc: dict) -> int:
    return max(e["day"] + max([s[0] for s in e.get("steps", [])] or [0]) for e in sc["entries"])


def _step_files(text: str, cast: dict[str, _Kid], keys: list[str] | None) -> list[_Kid]:
    """The files a step goes in: the given cast keys, else the students the text names, else all."""
    if keys:
        return [cast[k] for k in keys]
    named = [k for k in cast.values()
             if re.search(rf"(?<![א-ת])[ומלבהשכ]{{0,2}}{re.escape(k.name.split()[0])}(?![א-ת])", text)]
    return named or list(cast.values())


def _at(day: date, rng: random.Random, hour_from: int = 8, hour_to: int = 14) -> datetime:
    t = dtime(rng.randint(hour_from, hour_to), rng.choice(range(0, 60, 5)))
    return datetime.combine(day, t, TZ)


def run(session: Session, now: datetime | None = None, seed: int = 2026) -> dict:
    """Writes the school year once. A scenario added to the yaml later is written on a later run, with
    students of the school who have no file yet. Returns {"students": [...], "latest": [...assessment ids],
    "scenarios": [...ids written]}."""
    meta = session.get(models.AppMeta, META_KEY)
    all_scenarios = load()
    done = set(meta.value.get("scenarios") or [sc["id"] for sc in all_scenarios[:FIRST_LOAD]]) if meta else set()
    scenarios = [sc for sc in all_scenarios if sc["id"] not in done]
    if meta and not scenarios:
        return meta.value
    now = now or datetime.now(UTC)
    rng = random.Random(seed + len(done))
    staff = {k: session.scalar(select(models.Staff.id).where(models.Staff.email == e)) for k, e in STAFF.items()}
    if meta:
        if any(w.get("names") for sc in scenarios for w in sc["cast"].values()):
            raise ValueError("a scenario added later cannot rename a student of the school (names)")
        casts = _cast(rng, scenarios, _without_files(session))
    else:
        existing: dict[str, int] = {}
        for c in session.scalars(select(models.Student.class_name)):
            existing[c] = existing.get(c, 0) + 1
        kids = _new_students(rng, existing)
        casts = _cast(rng, scenarios, kids)
        for k in kids:
            k.row = models.Student(name=k.name, class_name=k.class_name, gender=k.gender)
            session.add(k.row)
    session.flush()

    days = school_days()
    start: dict[str, int] = {}
    entries = []      # (occurred_at, scenario, entry, cast, day index)
    for sc in scenarios:
        last = len(days) - 1 - _span(sc)
        base = [start[w["same_as"].split(".")[0]] for w in sc["cast"].values() if w.get("same_as")]
        if sc.get("start") == "latest":          # its last entry falls on the last school day
            start[sc["id"]] = last
        elif isinstance(sc.get("start"), int):   # a fixed school day
            start[sc["id"]] = min(sc["start"], last)
        else:
            start[sc["id"]] = min(max(base) + sc.get("gap", 0), last) if base else rng.randint(0, last)
        for e in sc["entries"]:
            i = start[sc["id"]] + e["day"]
            entries.append((_at(days[i], rng), sc, e, casts[sc["id"]], i))
    entries.sort(key=lambda x: x[0])

    recipients = incidents._red_flag_recipients(session)
    latest: dict[int, tuple[datetime, models.Assessment]] = {}
    for at, sc, e, cast, i in entries:
        text = render(" ".join(e["text"].split()), cast)
        types = sorted(e.get("types", []), key=incidents.TYPE_ORDER.index)
        kind, from_session = e["kind"], False
        terms = red_flags.check(text, types)
        if kind == "session" and (terms or e.get("refile")):
            if not (terms and e.get("refile")):
                raise ValueError(f"{sc['id']}: a session with red-flag terms must be marked refile, and only then")
            kind, from_session, types = "incident", True, red_flags.types_for(terms)
            terms = red_flags.check(text, types)
        roles = ({k: (e.get("roles") or {}).get(k, "involved") for k in cast} if kind == "incident" else {})
        by = staff[e.get("by", "counselor" if e["kind"] == "session" else "coordinator")]
        written = at + timedelta(minutes=rng.randint(10, 90))
        inc = models.Incident(kind=kind, from_session=from_session, created_by=by, created_at=written)
        session.add(inc)
        session.flush()
        session.add(models.IncidentVersion(incident_id=inc.id, version=1, occurred_at=at, types=types,
                                           description=text, red_flag=bool(terms), red_flag_terms=terms,
                                           edited_by=by, created_at=written))
        session.flush()
        for key, kid in cast.items():
            session.add(models.Participant(incident_id=inc.id, incident_version=1, student_id=kid.row.id,
                                           role=roles.get(key)))
            a = models.Assessment(incident_id=inc.id, incident_version=1, student_id=kid.row.id,
                                  status="superseded", created_at=written, updated_at=written)
            session.add(a)
            latest[kid.row.id] = (at, a)
        if terms:
            for sid in recipients:
                session.add(models.Alert(staff_id=sid, incident_id=inc.id, incident_version=1, kind="red_flag",
                                         reason="Red flag: " + ", ".join(terms), status="closed",
                                         note="טופל — הצעדים מתועדים בתיק", created_at=written,
                                         read_at=written + timedelta(minutes=20)))
        for offset, who, step, *keys in e.get("steps", []):
            day, step = days[min(i + offset, len(days) - 1)], render(step, cast)
            for kid in _step_files(step, cast, keys[0] if keys else None):
                session.add(models.TreatmentStep(
                    incident_id=inc.id, student_id=kid.row.id, text=step, taken_on=day,
                    created_by=staff[who], created_at=_at(day, rng, 13, 16)))
    session.flush()
    for _, a in latest.values():
        # Left for the agent; "failed" is what the retry endpoint picks up.
        a.status, a.created_at, a.updated_at = "failed", now, now
    session.flush()
    old = meta.value if meta else {"students": [], "latest": []}
    result = {"students": sorted(set(old["students"]) | set(latest)),
              "latest": sorted(old["latest"] + [a.id for _, a in latest.values()]),
              "scenarios": [sc["id"] for sc in all_scenarios if sc["id"] in done or sc in scenarios]}
    if len(result["students"]) != FILES:
        raise ValueError(f"{len(result['students'])} students have files, expected {FILES}")
    if meta:
        meta.value = result
    else:
        session.add(models.AppMeta(key=META_KEY, value=result))
    session.commit()
    return result


def _api(base: str, token: str, staff_id: int, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(base + path, method="POST", data=json.dumps(body or {}).encode(),
                                 headers={"X-Service-Token": token, "X-Staff-Id": str(staff_id),
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def assess(session: Session, base: str, token: str, batch: int = 5, timeout: int = 540) -> None:
    ids = session.get(models.AppMeta, META_KEY).value["latest"]
    principal = session.scalar(select(models.Staff.id).where(models.Staff.email == STAFF["principal"]))
    A = models.Assessment
    while True:
        session.expire_all()
        todo = list(session.scalars(select(A.id).where(A.id.in_(ids), A.status == "failed").order_by(A.id)))
        if not todo:
            break
        for aid in todo[:batch]:
            _api(base, token, principal, f"/assessments/{aid}/retry")
        t0 = time.time()
        while time.time() - t0 < timeout:
            session.expire_all()
            if not session.scalar(select(A.id).where(A.id.in_(todo[:batch]), A.status == "pending").limit(1)):
                break
            time.sleep(5)
        print(f"batch done; {max(len(todo) - batch, 0)} left", flush=True)


def review(session: Session, base: str, token: str) -> int:
    ids = session.get(models.AppMeta, META_KEY).value["latest"]
    principal = session.scalar(select(models.Staff.id).where(models.Staff.email == STAFF["principal"]))
    A, V = models.Assessment, models.IncidentVersion
    cutoff = datetime.combine(REVIEW_BEFORE, dtime(0), TZ)
    rows = session.execute(select(A).join(V, (V.incident_id == A.incident_id) & (V.version == A.incident_version))
                           .where(A.id.in_(ids), A.status == "pending_review", V.occurred_at < cutoff)).scalars().all()
    for a in rows:
        _api(base, token, principal, f"/assessments/{a.id}/review",
             {"final_level": a.level, "final_escalate": bool(a.escalate)})
    return len(rows)


if __name__ == "__main__":
    import db
    import migrations

    cmd = sys.argv[1]
    with db.SessionLocal() as s:
        if cmd == "load":
            models.Base.metadata.create_all(db.engine)
            migrations.run(db.engine)
            r = run(s)
            print(f"{len(r['students'])} files, {len(r['latest'])} assessments left for the agent")
        elif cmd == "assess":
            assess(s, sys.argv[2], sys.argv[3])
        elif cmd == "review":
            print(f"reviewed {review(s, sys.argv[2], sys.argv[3])}")
