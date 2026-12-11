import pytest

import knowledge
from conftest import ADMIN, COORDINATOR, COUNSELOR, PRINCIPAL, as_staff
from errors import ApiError
from main import app

META = {"filename": "tak.md", "uploaded_at": "2026-12-11T10:00:00+00:00", "chars": 120, "mode": "full",
        "text": "פרק א: הורים יעודכנו עד סוף השבוע."}


class FakeKnowledge:
    def __init__(self, fail: ApiError | None = None):
        self.meta, self.fail, self.calls = None, fail, []

    def _check(self):
        if self.fail:
            raise self.fail

    def get(self):
        self.calls.append("get")
        self._check()
        if not self.meta:
            raise ApiError(404, "NO_REGULATIONS", "none")
        return self.meta

    def put(self, filename, content_b64):
        self.calls.append(("put", filename, content_b64))
        self._check()
        self.meta = {**META, "filename": filename}
        return self.meta

    def delete(self):
        self.calls.append("delete")
        self._check()
        if not self.meta:
            raise ApiError(404, "NO_REGULATIONS", "none")
        self.meta = None


@pytest.fixture
def fake():
    f = FakeKnowledge()
    app.dependency_overrides[knowledge.client] = lambda: f
    yield f
    app.dependency_overrides.pop(knowledge.client, None)


UPLOAD = {"filename": "tak.md", "content_b64": "15DXkQ=="}


def test_view_empty_then_upload_then_remove(client, fake):
    assert client.get("/school/regulations", headers=as_staff(COUNSELOR)).json()["error"]["code"] == "NO_REGULATIONS"
    r = client.put("/school/regulations", json=UPLOAD, headers=as_staff(COUNSELOR))
    assert r.status_code == 200 and r.json()["filename"] == "tak.md"
    assert fake.calls[-1] == ("put", "tak.md", "15DXkQ==")
    assert client.get("/school/regulations", headers=as_staff(COORDINATOR)).json()["mode"] == "full"
    assert client.delete("/school/regulations", headers=as_staff(PRINCIPAL)).status_code == 204
    assert client.get("/school/regulations", headers=as_staff(COUNSELOR)).status_code == 404


def test_upload_and_remove_need_school_manage(client, fake):
    assert client.put("/school/regulations", json=UPLOAD, headers=as_staff(COORDINATOR)).status_code == 403
    assert client.delete("/school/regulations", headers=as_staff(COORDINATOR)).status_code == 403
    assert client.put("/school/regulations", json=UPLOAD, headers=as_staff(ADMIN)).status_code == 200
    assert fake.calls.count("delete") == 0


def test_knowledge_errors_pass_through(client):
    f = FakeKnowledge(fail=ApiError(415, "DOC_NOT_SUPPORTED", "save as docx"))
    app.dependency_overrides[knowledge.client] = lambda: f
    try:
        r = client.put("/school/regulations", json={**UPLOAD, "filename": "a.doc"}, headers=as_staff(COUNSELOR))
    finally:
        app.dependency_overrides.pop(knowledge.client, None)
    assert r.status_code == 415 and r.json()["error"]["code"] == "DOC_NOT_SUPPORTED"


def test_not_configured_is_503(client, monkeypatch):
    monkeypatch.setattr(knowledge, "settings", lambda: type("S", (), {"knowledge_url": None, "knowledge_token": None})())
    r = client.get("/school/regulations", headers=as_staff(COUNSELOR))
    assert r.status_code == 503 and r.json()["error"]["code"] == "KNOWLEDGE_UNAVAILABLE"
