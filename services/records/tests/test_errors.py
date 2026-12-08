from conftest import SERVICE


def test_validation_error_format(client):
    r = client.post("/auth/login", json={}, headers=SERVICE)
    assert r.status_code == 422
    body = r.json()
    assert body["error"]["code"] == "VALIDATION"
    assert body["error"]["details"]["fields"]


def test_unknown_route_json(client):
    r = client.get("/nope", headers=SERVICE)
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_health_needs_no_token(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
