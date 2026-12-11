import json

import httpx
import respx
from fastapi.testclient import TestClient

import main
import roles_suggest
from test_plan_graph import FakeLLM, R

ALON = {"id": 6, "name": "אלון מזרחי", "gender": "male"}
NOAM = {"id": 2, "name": "נועם פרץ", "gender": "male"}
FE = {"X-Service-Token": "frontend-at-agent-token", "X-Staff-Id": "5"}


def answer(d):
    return json.dumps(d, ensure_ascii=False)


class Boom:
    def invoke(self, *a, **k):
        raise RuntimeError("bedrock down")


def test_maps_aliases_back_to_ids():
    llm = FakeLLM(answer({"תלמיד א'": "initiator", "תלמיד ב'": "target"}))
    out = roles_suggest.suggest(llm, "אלון מזרחי קילל את נועם פרץ בהפסקה", [ALON, NOAM], staff_names=[])
    assert out == {6: "initiator", 2: "target"}
    assert "אלון" not in llm.prompts[0] and "נועם" not in llm.prompts[0] and "מזרחי" not in llm.prompts[0]


def test_unmentioned_student_still_gets_alias():
    llm = FakeLLM(answer({"תלמיד א'": "initiator", "תלמיד ב'": "target"}))
    out = roles_suggest.suggest(llm, "קילל את נועם פרץ ואמר לו שהוא מניאק", [ALON, NOAM], staff_names=[])
    assert set(out) == {6, 2}
    assert "תלמיד א'" in llm.prompts[0] and "תלמיד ב'" in llm.prompts[0]


def test_staff_names_not_sent():
    llm = FakeLLM(answer({}))
    roles_suggest.suggest(llm, "אלון מזרחי קילל את נועם פרץ ליד נועה ברק", [ALON, NOAM], staff_names=["נועה ברק"])
    assert "ברק" not in llm.prompts[0]


def test_same_name_students_left_to_staff():
    a, b = {"id": 3, "name": "נועם כהן", "gender": "male"}, {"id": 4, "name": "נועם כהן", "gender": "male"}
    llm = FakeLLM(answer({"תלמיד א'": "initiator", "תלמיד ב'": "target", "תלמיד ג'": "witness"}))
    out = roles_suggest.suggest(llm, "נועם כהן דחף את אלון מזרחי ליד הכיתה", [a, b, ALON], staff_names=[])
    assert 3 not in out and 4 not in out


def test_bad_values_dropped():
    llm = FakeLLM(answer({"תלמיד א'": "boss", "תלמיד ז'": "target", "תלמיד ב'": "witness"}))
    out = roles_suggest.suggest(llm, "אלון מזרחי קילל את נועם פרץ בהפסקה", [ALON, NOAM], staff_names=[])
    assert out == {2: "witness"}


def test_skips_model():
    llm = FakeLLM()
    assert roles_suggest.suggest(llm, "אלון מזרחי קילל את נועם", [ALON], staff_names=[]) == {}
    assert roles_suggest.suggest(llm, "קילל אותו", [ALON, NOAM], staff_names=[]) == {}
    assert llm.prompts == []


def test_model_error_or_garbage_is_empty():
    assert roles_suggest.suggest(Boom(), "אלון מזרחי קילל את נועם פרץ", [ALON, NOAM], staff_names=[]) == {}
    assert roles_suggest.suggest(FakeLLM("לא JSON"), "אלון מזרחי קילל את נועם פרץ", [ALON, NOAM],
                                 staff_names=[]) == {}


@respx.mock
def test_api(respx_mock):
    respx_mock.get(f"{R}/staff/names").mock(return_value=httpx.Response(200, json=["נועה ברק"]))
    respx_mock.get(f"{R}/students").mock(return_value=httpx.Response(200, json=[]))
    main.app.state.suggest_llm = FakeLLM(answer({"תלמיד א'": "initiator", "תלמיד ב'": "target"}))
    c = TestClient(main.app)
    body = {"description": "אלון מזרחי קילל את נועם פרץ", "students": [ALON, NOAM]}
    assert c.post("/roles/suggest", json=body).status_code == 401
    r = c.post("/roles/suggest", json=body, headers=FE)
    assert r.status_code == 200, r.text
    assert r.json() == {"roles": {"6": "initiator", "2": "target"}}


@respx.mock
def test_api_records_down_still_200(respx_mock):
    respx_mock.get(f"{R}/staff/names").mock(return_value=httpx.Response(503))
    main.app.state.suggest_llm = FakeLLM(answer({"תלמיד א'": "initiator"}))
    r = TestClient(main.app).post("/roles/suggest", headers=FE,
                                  json={"description": "אלון מזרחי קילל את נועם פרץ", "students": [ALON, NOAM]})
    assert r.status_code == 200 and r.json() == {"roles": {}}


def test_unpicked_students_and_classes_not_sent():
    roster = [{**ALON, "class_name": "ח1"}, {**NOAM, "class_name": "ח1"},
              {"id": 9, "name": "דנה לוי", "class_name": "ט2", "gender": "female"}]
    llm = FakeLLM(answer({"תלמיד א'": "initiator", "תלמיד ב'": "target"}))
    out = roles_suggest.suggest(llm, "אלון מזרחי קילל את נועם פרץ, ודנה לוי מכיתה ט2 ראתה", [ALON, NOAM],
                                staff_names=[], roster=roster)
    assert "דנה" not in llm.prompts[0] and "ט2" not in llm.prompts[0]
    assert out == {6: "initiator", 2: "target"}


@respx.mock
def test_api_uses_roster(respx_mock):
    respx_mock.get(f"{R}/staff/names").mock(return_value=httpx.Response(200, json=[]))
    respx_mock.get(f"{R}/students").mock(return_value=httpx.Response(200, json=[
        {"id": 9, "name": "דנה לוי", "class_name": "ט2", "gender": "female", "level": None}]))
    llm = FakeLLM(answer({}))
    main.app.state.suggest_llm = llm
    TestClient(main.app).post("/roles/suggest", headers=FE,
                              json={"description": "אלון מזרחי קילל את נועם פרץ ליד דנה לוי", "students": [ALON, NOAM]})
    assert "דנה" not in llm.prompts[0]
