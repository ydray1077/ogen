import re
from collections import Counter
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select

import db
import demo_school
import models
import red_flags

NOW = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)
TZ = ZoneInfo("Asia/Jerusalem")


@pytest.fixture
def loaded():
    with db.SessionLocal() as s:
        return demo_school.run(s, now=NOW)


class _S:
    def __init__(self, gender):
        self.name, self.gender = "פלוני אלמוני", gender


@pytest.mark.parametrize("gender", ["male", "female"])
def test_every_text_renders_without_leftover_tokens(gender):
    for sc in demo_school.load():
        cast = {k: _S(gender) for k in sc["cast"]}
        for e in sc["entries"]:
            for text in [e["text"], *[st[2] for st in e.get("steps", [])]]:
                out = demo_school.render(text, cast)
                assert not set("{}|") & set(out), (sc["id"], out)


def test_school_days_skip_weekends_and_holidays():
    days = demo_school.school_days()
    assert days[0] == date(2026, 9, 1) and days[-1] <= date(2026, 12, 3)
    assert all(d.weekday() not in (4, 5) for d in days)        # no Friday or Saturday
    for holiday in [date(2026, 9, 13), date(2026, 9, 21), date(2026, 9, 28), date(2026, 10, 1)]:
        assert holiday not in days


def test_school_of_150_with_82_files(loaded):
    with db.SessionLocal() as s:
        per_class = Counter(s.scalars(select(models.Student.class_name)).all())
        names = s.scalars(select(models.Student.name)).all()
        with_files = set(s.scalars(select(models.Participant.student_id)).all())
    assert sum(per_class.values()) == 150
    assert set(per_class) == {"ז1", "ז2", "ח1", "ח2", "ט1", "ט2"} and set(per_class.values()) == {25}
    assert len(set(names)) == 150
    assert with_files == set(loaded["students"]) and len(with_files) == demo_school.FILES == 82


def test_entries_dates_roles_and_flags(loaded):
    with db.SessionLocal() as s:
        rows = s.execute(select(models.Incident, models.IncidentVersion)
                         .join(models.IncidentVersion, models.IncidentVersion.incident_id == models.Incident.id)).all()
        parts = s.scalars(select(models.Participant)).all()
        steps = s.scalars(select(models.TreatmentStep)).all()
        alerts = s.scalars(select(models.Alert)).all()
    school = set(demo_school.school_days())
    kinds = Counter(i.kind for i, _ in rows)
    assert kinds["session"] > kinds["incident"] > 15
    occurred = {}
    for inc, v in rows:
        local = v.occurred_at.astimezone(TZ)
        assert local.date() in school and 8 <= local.hour < 15
        assert inc.created_at >= v.occurred_at and inc.created_at.date() == v.occurred_at.date()
        terms = red_flags.check(v.description, v.types)
        assert v.red_flag == bool(terms) and v.red_flag_terms == terms
        if inc.kind == "session":
            assert not terms and v.types == []
        occurred[inc.id] = local.date()
    assert any(i.from_session for i, _ in rows)
    kind_of = {i.id: i.kind for i, _ in rows}
    for p in parts:
        assert (p.role is None) == (kind_of[p.incident_id] == "session")
    flagged = {inc.id for inc, v in rows if v.red_flag}
    assert flagged and {a.incident_id for a in alerts if a.kind == "red_flag"} == flagged
    assert all(a.status == "closed" for a in alerts)
    assert len(steps) > len(rows)
    for st in steps:
        assert occurred[st.incident_id] <= st.taken_on <= date(2026, 12, 10)
        assert st.taken_on in school


def test_only_each_students_latest_assessment_is_left_to_run(loaded):
    with db.SessionLocal() as s:
        rows = s.execute(select(models.Assessment, models.IncidentVersion.occurred_at)
                         .join(models.IncidentVersion, (models.IncidentVersion.incident_id == models.Assessment.incident_id)
                               & (models.IncidentVersion.version == models.Assessment.incident_version))).all()
    latest = {}
    for a, at in rows:
        if a.student_id not in latest or at > latest[a.student_id][1]:
            latest[a.student_id] = (a, at)
    assert sorted(a.id for a, _ in latest.values()) == sorted(loaded["latest"])
    for a, _ in rows:
        assert a.status == ("failed" if a.id in loaded["latest"] else "superseded")


def test_run_twice_changes_nothing(loaded):
    with db.SessionLocal() as s:
        again = demo_school.run(s, now=NOW)
        n = s.scalar(select(func.count()).select_from(models.Incident))
    assert again == loaded
    with db.SessionLocal() as s:
        assert s.scalar(select(func.count()).select_from(models.Incident)) == n


def test_a_group_steps_go_only_to_the_files_they_are_about():
    class K:
        def __init__(self, name):
            self.name = name
    cast = {"A": K("עומרי רבינוביץ"), "B": K("רון גורדון")}
    assert demo_school._step_files("שיחה עם עומרי. הוריו זומנו.", cast, None) == [cast["A"]]
    assert demo_school._step_files("שיחה תומכת ברון ובהוריו", cast, None) == [cast["B"]]
    assert demo_school._step_files("שיחת גישור בין השניים", cast, None) == [cast["A"], cast["B"]]
    assert demo_school._step_files("שיחה עם רון: אין פניות מעומרי", cast, ["B"]) == [cast["B"]]


def test_every_first_name_in_a_text_is_a_student_of_that_entry(loaded):
    """The anonymizer swaps any student's first name for an alias, so a name that is also a word ("בן הזוג")
    or a name from another story would garble what the agent reads."""
    with db.SessionLocal() as s:
        firsts = {n.split()[0] for n in s.scalars(select(models.Student.name))}
        cast = {}
        for p, name in s.execute(select(models.Participant, models.Student.name)
                                 .join(models.Student, models.Student.id == models.Participant.student_id)):
            cast.setdefault(p.incident_id, set()).add(name.split()[0])
        texts = [(v.incident_id, v.description) for v in s.scalars(select(models.IncidentVersion))]
        texts += [(t.incident_id, t.text) for t in s.scalars(select(models.TreatmentStep))]
    words = re.compile(r"[א-ת\"']+")
    for incident_id, text in texts:
        for w in words.findall(text):
            hits = {w[i:] for i in range(4) if w[i:] in firsts and set(w[:i]) <= set("ומלבהשכ")}
            assert hits <= cast[incident_id], (text, hits)


def test_scenarios_added_later_go_to_students_without_a_file(monkeypatch):
    """A school loaded before the pattern stories were in the yaml (its meta has no scenario list) gets only
    those stories on the next load, for students who had no file, and only their assessments are left to run."""
    every = demo_school.load()
    added_ids = [sc["id"] for sc in every[demo_school.FIRST_LOAD:]]
    monkeypatch.setattr(demo_school, "load", lambda: every[:demo_school.FIRST_LOAD])
    monkeypatch.setattr(demo_school, "FILES", 75)
    with db.SessionLocal() as s:
        first = demo_school.run(s, now=NOW)
        meta = s.get(models.AppMeta, demo_school.META_KEY)
        meta.value = {k: v for k, v in first.items() if k != "scenarios"}      # as the first schools stored it
        s.commit()
        before = s.scalar(select(func.count()).select_from(models.Incident))
    monkeypatch.undo()
    added = [sc for sc in every if sc["id"] in added_ids]
    with db.SessionLocal() as s:
        after = demo_school.run(s, now=NOW)
        assert demo_school.run(s, now=NOW) == after
        new = set(after["students"]) - set(first["students"])
        assert len(new) == sum(len(sc["cast"]) for sc in added) and len(after["students"]) == demo_school.FILES
        assert s.scalar(select(func.count()).select_from(models.Student)) == 150
        rows = s.execute(select(models.Incident, models.IncidentVersion)
                         .join(models.IncidentVersion, models.IncidentVersion.incident_id == models.Incident.id)
                         .where(models.Incident.id > 0)).all()
        mine = {i.id for i, _ in rows} - set(range(before + 1))
        assert len(mine) == sum(len(sc["entries"]) for sc in added)
        assert all(i.kind == "session" and not v.red_flag for i, v in rows if i.id in mine)
        quiet = s.scalars(select(models.IncidentVersion.occurred_at).join(
            models.Participant, models.Participant.incident_id == models.IncidentVersion.incident_id)
            .where(models.Participant.student_id.in_(new))).all()
        assert max(q.astimezone(TZ).date() for q in quiet) == demo_school.school_days()[-1]
        for sid in new:
            kid = s.get(models.Student, sid)
            assert kid.class_name[0] in "זחט"
        fresh = set(after["latest"]) - set(first["latest"])
        assert len(fresh) == len(new) and set(first["latest"]) <= set(after["latest"])
        assert all(s.get(models.Assessment, a).status == "failed" for a in fresh)
        assert after["scenarios"] == [sc["id"] for sc in every]
