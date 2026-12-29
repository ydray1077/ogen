import models
from conftest import ADMIN, COUNSELOR, as_staff, staff_id
from helpers import incident_body, rows

AGENT = {"X-Service-Token": "test-agent-token"}

LINE = {"kind": "must", "text": "ליידע את מנהל בית הספר", "chunk_id": 12, "circular_number": "418",
        "circular_title": "אובדנות ילדים ובני נוער", "section": "4.1", "section_title": "יידוע",
        "quote": "א. יש ליידע את מנהל בית הספר"}


def plan(**kw):
    return {"lines": [LINE], "removed_lines": 0, "not_found_types": [], "skill_version": "abc123",
            "model": "us.anthropic.claude-sonnet-5-5", **kw}


def as_agent(email):
    return {**AGENT, "X-Staff-Id": str(staff_id(email))}


def test_create_plan_versions(client):
    a = client.post("/students/3/plans", json=plan(), headers=as_agent(COUNSELOR))
    b = client.post("/students/3/plans", json=plan(removed_lines=2), headers=as_agent(COUNSELOR))
    assert a.status_code == b.status_code == 201
    assert (a.json()["version"], b.json()["version"]) == (1, 2)
    assert b.json()["lines"][0]["quote"] == LINE["quote"]


def test_create_plan_logs_access(client):
    client.post("/students/3/plans", json=plan(), headers=as_agent(COUNSELOR))
    log = rows(models.AccessLog, models.AccessLog.action == "create_plan")
    assert len(log) == 1 and log[0].service == "agent" and log[0].staff_id == staff_id(COUNSELOR)


def test_create_plan_needs_permission(client):
    r = client.post("/students/3/plans", json=plan(), headers=as_agent(ADMIN))
    assert r.status_code == 403


def test_bad_kind_422(client):
    r = client.post("/students/3/plans", json=plan(lines=[{**LINE, "kind": "maybe"}]), headers=as_agent(COUNSELOR))
    assert r.status_code == 422


def test_steps_keep_their_order_and_time(client):
    lines = [{**LINE, "text": "ראשון", "when": "now"}, {**LINE, "text": "שני", "when": "days"}, LINE]
    client.post("/students/3/plans", json=plan(lines=lines), headers=as_agent(COUNSELOR))
    got = client.get("/students/3/plans/latest", headers=as_staff(COUNSELOR)).json()["lines"]
    assert [(l["text"], l["when"]) for l in got] == [("ראשון", "now"), ("שני", "days"), (LINE["text"], None)]
    bad = client.post("/students/3/plans", json=plan(lines=[{**LINE, "when": "someday"}]), headers=as_agent(COUNSELOR))
    assert bad.status_code == 422


def test_unknown_student_404(client):
    r = client.post("/students/999/plans", json=plan(), headers=as_agent(COUNSELOR))
    assert r.status_code == 404


def test_latest_plan(client):
    client.post("/students/3/plans", json=plan(), headers=as_agent(COUNSELOR))
    client.post("/students/3/plans", json=plan(not_found_types=["other"]), headers=as_agent(COUNSELOR))
    r = client.get("/students/3/plans/latest", headers=as_staff(COUNSELOR))
    assert r.status_code == 200
    assert r.json()["version"] == 2 and r.json()["not_found_types"] == ["other"]


def test_latest_plan_404(client):
    r = client.get("/students/3/plans/latest", headers=as_staff(COUNSELOR))
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "PLAN_NOT_FOUND"


def test_agent_reading_file_logs_service_agent(client):
    client.post("/incidents", json=incident_body(student_ids=[3]), headers=as_staff(COUNSELOR))
    client.get("/students/3/file", headers=as_agent(COUNSELOR))
    log = rows(models.AccessLog, models.AccessLog.action == "view_file")
    assert [x.service for x in log] == ["agent"]


def test_plan_line_keeps_the_entry_it_answers(client):
    line = {**LINE, "entry": {"date": "2026-12-06", "kind": "incident", "types": ["violence"]}}
    r = client.post("/students/3/plans", json=plan(lines=[line, {**LINE, "entry": None}]), headers=as_agent(COUNSELOR))
    assert r.status_code == 201
    got = client.get("/students/3/plans/latest", headers=as_staff(COUNSELOR)).json()["lines"]
    assert got[0]["entry"]["date"] == "2026-12-06" and got[1]["entry"] is None


def test_recommended_line_keeps_hat_and_source_kind(client):
    line = {**LINE, "kind": "recommended", "hat": "therapeutic", "collection": "psychology", "publisher": 'שפ"י',
            "circular_number": "IL7", "section": "עמ' 12"}
    r = client.post("/students/3/plans", json=plan(lines=[line]), headers=as_agent(COUNSELOR))
    assert r.status_code == 201
    got = client.get("/students/3/plans/latest", headers=as_staff(COUNSELOR)).json()["lines"][0]
    assert got["hat"] == "therapeutic" and got["collection"] == "psychology" and got["publisher"] == 'שפ"י'


def test_unknown_hat_422(client):
    line = {**LINE, "kind": "recommended", "hat": "boss"}
    assert client.post("/students/3/plans", json=plan(lines=[line]), headers=as_agent(COUNSELOR)).status_code == 422


REC = {"text": "קודם ביטחון ואז גבול.", "hats": ["therapeutic", "responsible"],
       "sources": [{"chunk_id": 9001, "quote": "להקשיב בלי להתווכח", "circular_number": "IL7", "circular_title": "בוחרים בחיים",
                    "section": "עמ' 12", "section_title": "בוחרים בחיים", "collection": "psychology", "publisher": 'שפ"י'}]}


def test_plan_stores_the_recommendation_and_drafts(client):
    draft = {**LINE, "kind": "draft", "hat": "therapeutic"}
    r = client.post("/students/3/plans", json=plan(lines=[LINE, draft], recommendation=REC), headers=as_agent(COUNSELOR))
    assert r.status_code == 201
    got = client.get("/students/3/plans/latest", headers=as_staff(COUNSELOR)).json()
    assert got["recommendation"]["text"] == REC["text"] and got["recommendation"]["hats"] == ["therapeutic", "responsible"]
    assert got["recommendation"]["sources"][0]["publisher"] == 'שפ"י'
    assert [l["kind"] for l in got["lines"]] == ["must", "draft"]


def test_recommendation_too_long_422(client):
    bad = {**REC, "text": "\n".join(["שורה"] * 5)}
    assert client.post("/students/3/plans", json=plan(recommendation=bad), headers=as_agent(COUNSELOR)).status_code == 422


def test_plan_without_recommendation_still_ok(client):
    assert client.post("/students/3/plans", json=plan(), headers=as_agent(COUNSELOR)).status_code == 201


def test_plan_line_keeps_highlights_and_in_force_date(client):
    line = {**LINE, "highlights": [[3, 12], [14, 20]], "effective_date": "2022-07-31"}
    r = client.post("/students/3/plans", json=plan(lines=[line, LINE]), headers=as_agent(COUNSELOR))
    assert r.status_code == 201
    got = client.get("/students/3/plans/latest", headers=as_staff(COUNSELOR)).json()["lines"]
    assert got[0]["highlights"] == [[3, 12], [14, 20]] and got[0]["effective_date"] == "2022-07-31"
    assert got[1]["highlights"] == [] and got[1]["effective_date"] is None


def test_highlight_outside_the_quote_422(client):
    for bad in ([[5, 3]], [[0, 999]], [[-1, 2]], [[1, 2, 3]]):
        r = client.post("/students/3/plans", json=plan(lines=[{**LINE, "highlights": bad}]),
                        headers=as_agent(COUNSELOR))
        assert r.status_code == 422, bad


SCHOOL = {"kind": "school", "text": "המחנך מעדכן את ההורים בשיחה", "chunk_id": 900, "circular_number": "school-regulations",
          "circular_title": "תקנון בית הספר", "section": "3", "section_title": "פרק ג", "quote": "פרק ג: המחנך מעדכן הורים.",
          "collection": "regulations", "publisher": "בית הספר"}
CONFLICT = {"note": "החוזר מחייב לעדכן הורים באותו יום; התקנון מאפשר עד סוף השבוע",
            "school": {"chunk_id": 901, "quote": "הורים יעודכנו עד סוף השבוע.", "section": "2",
                       "section_title": "פרק ב", "highlights": [[0, 10]]},
            "circular": {"chunk_id": 12, "quote": LINE["quote"], "circular_number": "418",
                         "circular_title": "אובדנות ילדים ובני נוער", "section": "4.1", "section_title": "יידוע",
                         "effective_date": "2022-07-31", "highlights": []}}


def test_plan_keeps_school_lines_and_conflicts(client):
    r = client.post("/students/3/plans", json=plan(lines=[LINE, SCHOOL], school_conflicts=[CONFLICT]),
                    headers=as_agent(COUNSELOR))
    assert r.status_code == 201
    got = client.get("/students/3/plans/latest", headers=as_staff(COUNSELOR)).json()
    assert got["lines"][1]["kind"] == "school" and got["lines"][1]["collection"] == "regulations"
    assert got["school_conflicts"][0]["note"].startswith("החוזר מחייב")
    assert got["school_conflicts"][0]["school"]["highlights"] == [[0, 10]]


def test_plan_without_regulations_has_no_conflicts(client):
    client.post("/students/3/plans", json=plan(), headers=as_agent(COUNSELOR))
    assert client.get("/students/3/plans/latest", headers=as_staff(COUNSELOR)).json()["school_conflicts"] == []


def test_conflict_highlight_outside_quote_422(client):
    bad = {**CONFLICT, "school": {**CONFLICT["school"], "highlights": [[0, 999]]}}
    r = client.post("/students/3/plans", json=plan(school_conflicts=[bad]), headers=as_agent(COUNSELOR))
    assert r.status_code == 422
