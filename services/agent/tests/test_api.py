import json

import httpx
import respx
from fastapi.testclient import TestClient

import main
from data import CHUNKS, STAFF, STUDENTS, file_for
from test_plan_graph import REPLIES, FakeLLM, K, R, _search, _sections

FE = {"X-Service-Token": "frontend-at-agent-token", "X-Staff-Id": "5"}
ME = {"staff_id": 5, "name": "נועה", "role": "יועצת", "permissions": ["plan.create", "student.view"]}


def client(llm):
    main.app.state.llm = llm
    return TestClient(main.app)


@respx.mock
def test_api_builds_plan(respx_mock):
    respx_mock.get(f"{R}/me").mock(return_value=httpx.Response(200, json=ME))
    respx_mock.get(f"{R}/students/3/file").mock(return_value=httpx.Response(200, json=file_for(3)))
    respx_mock.get(f"{R}/students").mock(return_value=httpx.Response(200, json=STUDENTS))
    respx_mock.get(f"{R}/staff/names").mock(return_value=httpx.Response(200, json=STAFF))
    respx_mock.post(f"{K}/search").mock(side_effect=_search)
    respx_mock.get(f"{K}/sections").mock(side_effect=lambda req: _sections(req, None))
    respx_mock.get(f"{K}/regulations").mock(return_value=httpx.Response(404, json={"error": {"code": "NO_REGULATIONS"}}))
    respx_mock.get(f"{K}/coverage").mock(return_value=httpx.Response(200, json={"violence": 3, "verbal_abuse": 2,
                                                                               "self_harm_concern": 4}))
    save = respx_mock.post(f"{R}/students/3/plans").mock(
        side_effect=lambda req: httpx.Response(201, json={**json.loads(req.content), "id": 1, "version": 4}))
    r = client(FakeLLM(*REPLIES)).post("/plans", json={"student_id": 3}, headers=FE)
    assert r.status_code == 201, r.text
    assert r.json()["version"] == 4
    assert save.calls.last.request.headers["X-Staff-Id"] == "5"
    assert save.calls.last.request.headers["X-Service-Token"] == "agent-at-records-token"


@respx.mock
def test_api_forbidden_without_plan_create(respx_mock):
    respx_mock.get(f"{R}/me").mock(return_value=httpx.Response(200, json={**ME, "permissions": ["student.view"]}))
    r = client(FakeLLM()).post("/plans", json={"student_id": 3}, headers=FE)
    assert r.status_code == 403
    assert r.json()["error"]["details"]["permission"] == "plan.create"


def test_api_needs_service_token():
    r = client(FakeLLM()).post("/plans", json={"student_id": 3}, headers={"X-Staff-Id": "5"})
    assert r.status_code == 401


def test_api_needs_staff_id():
    r = client(FakeLLM()).post("/plans", json={"student_id": 3}, headers={"X-Service-Token": "frontend-at-agent-token"})
    assert r.status_code == 401


@respx.mock
def test_api_records_down_503(respx_mock):
    respx_mock.get(f"{R}/me").mock(side_effect=httpx.ConnectError("down"))
    r = client(FakeLLM()).post("/plans", json={"student_id": 3}, headers=FE)
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "RECORDS_UNAVAILABLE"
