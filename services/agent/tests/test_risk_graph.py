import json
from datetime import datetime, timezone

import boto3
import httpx
import pytest
import respx
from moto import mock_aws

import risk_graph
import worker
from clients import RecordsClient
from data import STAFF, STUDENTS, file_for
from errors import ApiError
from test_plan_graph import FakeLLM, R

NOW = datetime(2026, 12, 9, tzinfo=timezone.utc)
RATING = json.dumps({
    "dimensions": {
        "severity": {"score": 2, "quotes": ["קילל את תלמיד ב'"]},
        "role": {"score": 2, "quotes": ["דחף את תלמיד ג'"]},
        "red_flag_signs": {"score": 3, "quotes": ["הוא רוצה למות"]},
        "protective_factors": {"score": 0, "quotes": []},
    },
    "inferred_role": "initiator",
}, ensure_ascii=False)


def mock_records(router, file=None):
    router.get(f"{R}/students/3/file").mock(return_value=httpx.Response(200, json=file or file_for(3)))
    router.get(f"{R}/students").mock(return_value=httpx.Response(200, json=STUDENTS))
    router.get(f"{R}/staff/names").mock(return_value=httpx.Response(200, json=STAFF))
    return router.put(f"{R}/assessments/41/result").mock(
        side_effect=lambda req: httpx.Response(200, json={"id": 41, "status": "pending_review"}))


def run(llm):
    records = RecordsClient(R, "agent-at-records-token")
    return risk_graph.run(risk_graph.build(llm, records, model_name="m"), assessment_id=41, student_id=3, now=NOW)


@respx.mock
def test_assessment_written_with_level_and_why(respx_mock):
    put = mock_records(respx_mock)
    run(FakeLLM(RATING))
    body = json.loads(put.calls.last.request.content)
    assert body["escalate"] is True               # red_flag_signs 3
    assert 1 <= body["level"] <= 4
    assert body["why"] and body["why"][0]["dimension"] == "red_flag_signs"
    assert body["dimensions"]["red_flag_signs"]["quotes"] == ["הוא רוצה למות"]
    assert body["patterns"]["incidents_30"] == 2 and "inferred_role" not in body
    assert "suggested_emotion" not in body
    assert "X-Staff-Id" not in put.calls.last.request.headers


@respx.mock
def test_model_never_sees_names(respx_mock):
    mock_records(respx_mock)
    llm = FakeLLM(RATING)
    run(llm)
    for s in STUDENTS:
        for part in s["name"].split():
            assert part not in llm.prompts[0]
    for n in STAFF:
        for part in n.split():
            assert part not in llm.prompts[0]


@respx.mock
def test_invalid_json_twice_raises(respx_mock):
    put = mock_records(respx_mock)
    with pytest.raises(ApiError):
        run(FakeLLM("x", "y"))
    assert not put.called


@respx.mock
def test_bad_values_are_clamped_not_fatal(respx_mock):
    put = mock_records(respx_mock)
    bad = json.dumps({"dimensions": {"severity": {"score": 9, "quotes": ["קילל את תלמיד ב'"]}},
                      "inferred_role": "boss", "suggested_emotion": {"state": "joy", "intensity": 7}})
    run(FakeLLM(bad))
    body = json.loads(put.calls.last.request.content)
    assert body["dimensions"]["severity"]["score"] == 3
    assert body["dimensions"]["role"]["unsupported"] is True
    assert "inferred_role" not in body and "suggested_emotion" not in body


@respx.mock
def test_sessions_only_file_is_assessed(respx_mock):
    sess = {"id": 5, "kind": "session", "version": 1, "occurred_at": "2026-12-08T09:00:00+00:00", "types": [],
            "description": "אמר שהוא רוצה למות", "red_flag": True, "my_role": None}
    put = mock_records(respx_mock, file=file_for(3, incidents=[sess]))
    run(FakeLLM(RATING))
    body = json.loads(put.calls.last.request.content)
    assert body["patterns"]["incidents_30"] == 0 and body["patterns"]["sessions_30"] == 1
    assert body["escalate"] is True


MSG = {"type": "IncidentLogged", "incident_id": 9, "kind": "incident", "version": 1, "student_ids": [3],
       "assessments": [{"assessment_id": 41, "student_id": 3}]}


@mock_aws
@respx.mock
def test_worker_deletes_message_on_success(respx_mock):
    mock_records(respx_mock)
    sqs = boto3.client("sqs", region_name="us-east-1")
    url = sqs.create_queue(QueueName="q")["QueueUrl"]
    sqs.send_message(QueueUrl=url, MessageBody=json.dumps(MSG, ensure_ascii=False))
    w = worker.Worker(sqs, url, lambda: FakeLLM(RATING), RecordsClient(R, "agent-at-records-token"), model_name="m")
    assert w.process_one(wait=0) is True
    assert "Messages" not in sqs.receive_message(QueueUrl=url, WaitTimeSeconds=0)


@mock_aws
@respx.mock
def test_worker_keeps_message_when_records_down(respx_mock):
    respx_mock.get(f"{R}/students/3/file").mock(side_effect=httpx.ConnectError("down"))
    sqs = boto3.client("sqs", region_name="us-east-1")
    url = sqs.create_queue(QueueName="q", Attributes={"VisibilityTimeout": "0"})["QueueUrl"]
    sqs.send_message(QueueUrl=url, MessageBody=json.dumps(MSG))
    w = worker.Worker(sqs, url, lambda: FakeLLM(RATING), RecordsClient(R, "agent-at-records-token"), model_name="m",
                      visibility=0)
    assert w.process_one(wait=0) is False
    assert sqs.receive_message(QueueUrl=url, WaitTimeSeconds=0).get("Messages")


@mock_aws
@respx.mock
def test_worker_ignored_result_still_deletes(respx_mock):
    mock_records(respx_mock)
    respx_mock.put(f"{R}/assessments/41/result").mock(
        return_value=httpx.Response(200, json={"ignored": True, "status": "superseded"}))
    sqs = boto3.client("sqs", region_name="us-east-1")
    url = sqs.create_queue(QueueName="q")["QueueUrl"]
    sqs.send_message(QueueUrl=url, MessageBody=json.dumps(MSG))
    w = worker.Worker(sqs, url, lambda: FakeLLM(RATING), RecordsClient(R, "agent-at-records-token"), model_name="m")
    assert w.process_one(wait=0) is True


@respx.mock
def test_reviewers_see_real_names_model_does_not(respx_mock):
    put = mock_records(respx_mock)
    llm = FakeLLM(RATING)
    run(llm)
    body = json.loads(put.calls.last.request.content)
    shown = json.dumps(body["why"], ensure_ascii=False) + json.dumps(body["dimensions"], ensure_ascii=False)
    assert "תלמיד ב'" not in shown and "תלמיד ג'" not in shown
    assert "תמר דהן" in shown or "נועם פרץ" in shown
    assert "תמר" not in llm.prompts[0]


@respx.mock
def test_risk_text_has_no_steps(respx_mock):
    f = file_for(3)
    f["incidents"][0]["steps"] = [{"text": "היועצת שוחחה עם ההורים", "taken_on": "2026-12-02", "author_name": "x"}]
    mock_records(respx_mock, file=f)
    llm = FakeLLM(RATING)
    run(llm)
    assert "צעדים שננקטו" not in llm.prompts[0] and "שוחחה עם ההורים" not in llm.prompts[0]


class Finder:
    def __init__(self, *names):
        self.names, self.texts = list(names), []

    def find(self, texts):
        self.texts = texts
        return self.names


def _with_finder(router, finder, llm):
    f = file_for(3)
    f["incidents"][0]["description"] += " אמא שלו, סיגלית, הגיעה."
    f["background"] = {"text": "גר עם סבא זלמן."}
    put = mock_records(router, f)
    graph = risk_graph.build(llm, RecordsClient(R, "agent-at-records-token"), names=finder)
    return put, lambda: risk_graph.run(graph, assessment_id=41, student_id=3, now=NOW)


@respx.mock
def test_names_found_in_the_text_never_reach_the_model_and_come_back_for_reviewers(respx_mock):
    rating = json.loads(RATING)
    rating["dimensions"]["protective_factors"] = {"score": 1, "quotes": ["אמא שלו, אדם 1, הגיעה."]}
    llm, finder = FakeLLM(json.dumps(rating, ensure_ascii=False)), Finder("סיגלית", "זלמן")
    put, go = _with_finder(respx_mock, finder, llm)
    go()
    assert "סיגלית" not in llm.prompts[0] and "זלמן" not in llm.prompts[0]
    assert any("סיגלית" in t for t in finder.texts) and any("זלמן" in t for t in finder.texts)
    assert json.loads(put.calls.last.request.content)["dimensions"]["protective_factors"]["quotes"] == ["אמא שלו, סיגלית, הגיעה."]


@respx.mock
def test_without_an_answer_from_the_finder_nothing_is_sent(respx_mock):
    class Down:
        def find(self, texts):
            raise ApiError(503, "NAMES_UNAVAILABLE", "x")
    llm = FakeLLM(RATING)
    put, go = _with_finder(respx_mock, Down(), llm)
    with pytest.raises(ApiError):
        go()
    assert llm.prompts == [] and not put.called
